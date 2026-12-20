"""Document processing pipeline: read -> ML service classify -> route -> extract fields -> dərkənar.

The routing decision is saved and announced before the slower LLM steps, so a letter is routed
as soon as the classifier (or its LLM fallback) has decided; fields and the dərkənar follow.

Runs in one background worker so the laptop's model handles one document at a
time (Ollama would queue parallel requests anyway).
"""
import asyncio
import logging
import time

import httpx
from pathlib import Path

from ..config import settings
from ..db import SessionLocal
from ..models import Assignment, Document, RoutingDecision
from ..services import active_departments, add_event, app_config, parse_date, routing_thresholds, serialize_document
from ..ws import hub
from . import intake, prompts
from .ollama_client import AIUnavailable, chat, chat_json

log = logging.getLogger(__name__)
MAX_CHARS = 12000
ML_TIMEOUT_S = 90
EXTRACTION_TOKENS = 600

_queue: asyncio.Queue[int] = asyncio.Queue()
_queued: set[int] = set()
_skip: set[int] = set()
_running: dict[int, asyncio.Task] = {}


def enqueue(doc_id: int) -> None:
    _skip.discard(doc_id)
    if doc_id in _queued:
        return
    _queued.add(doc_id)
    _queue.put_nowait(doc_id)


async def cancel(doc_id: int) -> bool:
    """Stop one document: drop it from the queue, or cancel its processing without stopping the worker."""
    task = _running.get(doc_id)
    if task and not task.done():
        task.cancel()
        await asyncio.wait({task}, timeout=10)
        return True
    if doc_id in _queued and doc_id not in _skip:
        _skip.add(doc_id)
        return True
    return False


async def worker() -> None:
    while True:
        doc_id = await _queue.get()
        _queued.discard(doc_id)
        try:
            if doc_id in _skip:
                _skip.discard(doc_id)
                continue
            task = asyncio.create_task(process(doc_id))
            _running[doc_id] = task
            try:
                await asyncio.wait({task})
            finally:
                _running.pop(doc_id, None)
                if not task.done():
                    task.cancel()
            if not task.cancelled() and task.exception():  # never let one bad document kill the worker
                log.error("processing failed for document %s", doc_id, exc_info=task.exception())
        finally:
            _queue.task_done()


async def _step(db, doc: Document, step: str) -> None:
    doc.processing_step = step
    db.commit()
    await hub.broadcast({"type": "processing_step", "document_id": doc.id, "step": step})


async def _data(doc: Document, step: str, **data) -> None:
    """Partial results as they happen, so the UI can show the model's work live (real values only)."""
    await hub.broadcast({"type": "processing_data", "document_id": doc.id, "step": step, "data": data})


async def classify(text: str, images: list[str], thresholds: dict[str, float]) -> dict | None:
    try:
        async with httpx.AsyncClient(timeout=ML_TIMEOUT_S) as client:
            r = await client.post(f"{settings.ml_url}/classify", json={"text": text, "images": images, **thresholds})
            r.raise_for_status()
            return r.json()
    except (httpx.HTTPError, ValueError) as e:
        log.warning("ML service failed: %r", e)
        return None


async def _read_scan(db, doc: Document, image_paths: list[Path]) -> str:
    ocr = await asyncio.to_thread(intake.tesseract_ocr, image_paths)
    if ocr and ocr[1] >= intake.OCR_MIN_CONFIDENCE:
        add_event(db, doc.id, "Sistem", f"Skan Tesseract OCR ilə oxundu (əminlik {round(ocr[1])}%)")
        return ocr[0]
    add_event(db, doc.id, "Sistem", "Skanın mətni aydın oxunmadı (əlyazma ola bilər) — şöbəni şəkildən dil modeli təyin edir")
    return ""


def _extraction_messages(depts, text: str, images: list[str]) -> list[dict]:
    system = {"role": "system", "content": prompts.system_prompt(depts)}
    if text:
        return [system, {"role": "user", "content": f"Sənəd:\n\n{text[:MAX_CHARS]}"}]
    return [system, {"role": "user", "content": "Sənəd şəkildədir. Onu diqqətlə oxu.", "images": images}]


def _review_reason(dept, config: dict) -> str | None:
    if not config["auto_routing"]:
        return f"Təklif: {dept.name} — avtomatik yönləndirmə söndürülüb, yoxlamaya göndərildi"
    if dept.code in config["always_review"]:
        return f"Təklif: {dept.name} — bu şöbənin sənədləri həmişə yoxlanılır"
    return None


def _decide(db, doc: Document, dept, ml: dict, note: str | None, evidence: list[str], latency_ms: int,
            config: dict) -> RoutingDecision:
    confidence = float(ml.get("confidence") or 0.0) if note is None else 0.0
    names_by_code = {d.code: d.name for d in active_departments(db) if d.code}
    scores = {names_by_code[t["label"]]: t["confidence"] for t in ml.get("top_k", []) if t.get("label") in names_by_code}
    decision = RoutingDecision(
        document_id=doc.id, suggested_department_id=dept.id, confidence=confidence,
        per_department_scores=scores, votes=[], source=ml.get("source"), evidence=evidence,
        model_name=f"router {ml.get('model_version', '')}".strip(), latency_ms=latency_ms,
    )
    db.add(decision)
    held = _review_reason(dept, config)
    if note is None and ml.get("needs_review") is False and held is None:
        executor = dept.executors[0] if dept.executors else None
        doc.status = "routed"
        db.add(Assignment(document_id=doc.id, department_id=dept.id, executor_id=executor.id if executor else None,
                          derkenar_text="", decided_by="ai"))
        add_event(db, doc.id, "AI", f"Avtomatik yönləndirildi: {dept.name} ({round(confidence * 100)}%)")
    else:
        doc.status = "pending_review"
        add_event(db, doc.id, "AI", note or held or f"Təklif: {dept.name} — yoxlamaya göndərildi")
    return decision


async def _announce(db, doc: Document) -> None:
    db.commit()
    db.refresh(doc)
    await hub.broadcast({"type": "document_routed", "document": serialize_document(doc, db)})


async def process(doc_id: int) -> None:
    db = SessionLocal()
    t0 = time.perf_counter()
    decision = None
    try:
        doc = db.get(Document, doc_id)
        if doc is None:
            return
        depts = active_departments(db)
        names = [d.name for d in depts]
        if not names:
            raise AIUnavailable("Aktiv şöbə yoxdur")

        await _step(db, doc, "ocr")
        images: list[str] = []
        image_paths: list[Path] = []
        note = ""
        if not doc.text and doc.file_path:
            got = await asyncio.to_thread(intake.read_file, Path(doc.file_path))
            doc.text, images, image_paths, note = got.text, got.images_b64, got.image_paths, got.note
            if note:
                add_event(db, doc.id, "Sistem", note)
            db.commit()
        if not doc.text and not images:
            raise AIUnavailable(note or "Sənəddən mətn çıxarmaq mümkün olmadı")
        if not doc.text:
            doc.text = await _read_scan(db, doc, image_paths)
            db.commit()
        page_images = [] if doc.text else images
        await _data(doc, "ocr", text=doc.text[:MAX_CHARS], is_image=bool(images))

        await _step(db, doc, "classify")
        config = app_config(db)
        ml = await classify(doc.text, page_images, routing_thresholds(config)) or {}
        label = ml.get("label")
        dept = next((d for d in depts if d.code and d.code == label), None)
        if not ml:
            note = "ML xidməti cavab vermədi — yoxlamaya göndərildi"
        elif dept is None:
            note = f"ML naməlum şöbə qaytardı ({label}) — yoxlamaya göndərildi" if label else "ML şöbəni təyin edə bilmədi — yoxlamaya göndərildi"
        else:
            note = None
        await _data(doc, "classify", label=label, confidence=float(ml.get("confidence") or 0.0) if note is None else 0.0,
                    source=ml.get("source"))
        if dept is not None:
            decision = _decide(db, doc, dept, ml, None, [], int((time.perf_counter() - t0) * 1000), config)
            await _announce(db, doc)

        if not config["ai_fields"]:
            if decision is None:
                raise AIUnavailable(note or "ML xidməti şöbəni təyin etmədi")
            executor = dept.executors[0] if dept.executors else None
            decision.derkenar_draft = prompts.derkenar_template(doc.title or "", executor.name if executor else dept.head, None)
            if doc.assignment and doc.assignment.decided_by == "ai" and not doc.assignment.derkenar_text:
                doc.assignment.derkenar_text = decision.derkenar_draft
            add_event(db, doc.id, "Sistem", "Sahələrin AI ilə çıxarılması söndürülüb — dərkənar şablondan yazıldı")
            doc.processing_step, doc.error = "done", None
            await _announce(db, doc)
            return

        await _step(db, doc, "extract")
        main = await chat_json(_extraction_messages(depts, doc.text, page_images), prompts.extraction_schema(names),
                               temperature=settings.main_temperature, num_predict=EXTRACTION_TOKENS)
        doc.title = (main.get("subject") or "")[:300] or doc.title
        doc.doc_type = main.get("doc_type")
        doc.sender = main.get("sender")
        doc.outgoing_number = main.get("outgoing_number")
        doc.doc_date = parse_date(main.get("doc_date"))
        doc.deadline = parse_date(main.get("deadline"))
        doc.summary = main.get("summary")
        doc.urgency = main.get("urgency")
        evidence = [e for e in (main.get("evidence") or []) if isinstance(e, str) and e.strip()][:6]
        if decision is None:
            dept = next((d for d in depts if d.name == main.get("department")), None)
            if dept is None:
                raise AIUnavailable("Model naməlum şöbə qaytardı")
            decision = _decide(db, doc, dept, ml, note, evidence, int((time.perf_counter() - t0) * 1000), config)
        decision.evidence = evidence
        db.commit()
        await _data(doc, "extract", text=doc.text[:MAX_CHARS], fields={
            "doc_type": doc.doc_type, "sender": doc.sender, "outgoing_number": doc.outgoing_number,
            "doc_date": main.get("doc_date"), "deadline": main.get("deadline"), "urgency": doc.urgency,
            "subject": doc.title, "summary": doc.summary,
        }, evidence=evidence, department=dept.name)

        await _step(db, doc, "derkenar")
        executor = dept.executors[0] if dept.executors else None
        draft = None
        try:
            draft = (await chat(
                prompts.derkenar_messages(doc.summary or doc.title or "", dept.name,
                                          executor.name if executor else dept.head, main.get("deadline")),
                temperature=0.3, num_predict=200,
            )).strip()
        except AIUnavailable as e:
            draft = prompts.derkenar_template(doc.title or "", executor.name if executor else dept.head, main.get("deadline"))
            add_event(db, doc.id, "Sistem", f"Dərkənar şablondan yazıldı (model cavab vermədi: {e})")
        await _data(doc, "derkenar", derkenar=draft, executor=executor.name if executor else None)
        db.refresh(doc)
        decision.derkenar_draft = draft
        if draft and doc.assignment and doc.assignment.decided_by == "ai" and not doc.assignment.derkenar_text:
            doc.assignment.derkenar_text = draft
        doc.processing_step = "done"
        doc.error = None
        await _announce(db, doc)
    except Exception as e:
        if not isinstance(e, AIUnavailable):
            log.exception("processing failed for document %s", doc_id)
            e = f"faylı oxumaq alınmadı: {type(e).__name__}"
        db.rollback()
        doc = db.get(Document, doc_id)
        if doc is None:
            return
        doc.error = str(e)
        if doc.status == "processing":
            doc.status, doc.processing_step = "pending_review", "failed"
            add_event(db, doc.id, "Sistem", f"AI emalı alınmadı ({e}) — insan yoxlamasına göndərildi")
        else:
            doc.processing_step = "done"
            add_event(db, doc.id, "Sistem", f"Sahələr və dərkənar hazırlanmadı ({e})")
        await _announce(db, doc)
    finally:
        db.close()
