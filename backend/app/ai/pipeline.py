"""Document processing pipeline: read -> extract -> ML service classify -> dərkənar -> route.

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
from ..services import active_departments, add_event, parse_date, serialize_document
from ..ws import hub
from . import intake, prompts
from .ollama_client import AIUnavailable, chat, chat_json

log = logging.getLogger(__name__)
MAX_CHARS = 12000
ML_TIMEOUT_S = 90
VISION_PROMPT = "Şəkildəki sənədin tam mətnini olduğu kimi köçür. Yalnız mətni yaz, izah əlavə etmə."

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


async def classify(text: str) -> dict | None:
    try:
        async with httpx.AsyncClient(timeout=ML_TIMEOUT_S) as client:
            r = await client.post(f"{settings.ml_url}/classify", json={"text": text})
            r.raise_for_status()
            return r.json()
    except (httpx.HTTPError, ValueError) as e:
        log.warning("ML service failed: %r", e)
        return None


def _user_message(text: str) -> dict:
    return {"role": "user", "content": f"Sənəd:\n\n{text[:MAX_CHARS]}"}


async def _read_scan(db, doc: Document, image_paths: list[Path], images: list[str]) -> str:
    ocr = await asyncio.to_thread(intake.tesseract_ocr, image_paths)
    if intake.looks_readable(ocr):
        add_event(db, doc.id, "Sistem", "Skan Tesseract OCR ilə oxundu")
        return ocr
    pages = []
    for number, image in enumerate(images, 1):
        try:
            pages.append(await chat([{"role": "user", "content": VISION_PROMPT, "images": [image]}],
                                    timeout=settings.vision_page_timeout, num_predict=2048))
        except AIUnavailable as e:
            log.warning("vision model could not read page %s of document %s: %s", number, doc.id, e)
    text = "\n\n".join(page.strip() for page in pages if page and page.strip())
    if text:
        add_event(db, doc.id, "Sistem", "Skan model ilə səhifə-səhifə oxundu")
        return text
    if ocr:
        add_event(db, doc.id, "Sistem", "Skan aydın oxunmadı, Tesseract mətni istifadə olundu")
        return ocr
    raise AIUnavailable("Skandan mətn çıxarmaq mümkün olmadı: nə Tesseract OCR, nə də model oxuya bildi")


async def process(doc_id: int) -> None:
    db = SessionLocal()
    t0 = time.perf_counter()
    try:
        doc = db.get(Document, doc_id)
        if doc is None:
            return
        depts = active_departments(db)
        names = [d.name for d in depts]
        if not names:
            raise AIUnavailable("Aktiv şöbə yoxdur")

        # 1. Reading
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
            doc.text = await _read_scan(db, doc, image_paths, images)
            db.commit()
        await _data(doc, "ocr", text=(doc.text or "")[:MAX_CHARS], is_image=bool(images))

        # 2. Extraction + classification in one structured call
        await _step(db, doc, "extract")
        system = {"role": "system", "content": prompts.system_prompt(depts)}
        schema = prompts.extraction_schema(names)
        main = await chat_json([system, _user_message(doc.text)], schema, temperature=settings.main_temperature)
        if main.get("department") not in names:
            raise AIUnavailable("Model naməlum şöbə qaytardı")

        doc.title = (main.get("subject") or "")[:300] or doc.title
        doc.doc_type = main.get("doc_type")
        doc.sender = main.get("sender")
        doc.outgoing_number = main.get("outgoing_number")
        doc.doc_date = parse_date(main.get("doc_date"))
        doc.deadline = parse_date(main.get("deadline"))
        doc.summary = main.get("summary")
        doc.urgency = main.get("urgency")
        evidence = [e for e in (main.get("evidence") or []) if isinstance(e, str) and e.strip()][:6]
        db.commit()
        await _data(doc, "extract", text=(doc.text or "")[:MAX_CHARS], fields={
            "doc_type": doc.doc_type, "sender": doc.sender, "outgoing_number": doc.outgoing_number,
            "doc_date": main.get("doc_date"), "deadline": main.get("deadline"), "urgency": doc.urgency,
            "subject": doc.title, "summary": doc.summary,
        }, evidence=evidence, department=main["department"])

        # 3. Department from the ML service
        await _step(db, doc, "classify")
        ml = await classify(doc.text) or {}
        label = ml.get("label")
        dept = next((d for d in depts if d.code and d.code == label), None)
        if not ml:
            note = "ML xidməti cavab vermədi — yoxlamaya göndərildi"
        elif dept is None:
            note = f"ML naməlum şöbə qaytardı ({label}) — yoxlamaya göndərildi"
        else:
            note = None
        dept = dept or next(d for d in depts if d.name == main["department"])
        confidence = float(ml.get("confidence", 0.0)) if note is None else 0.0
        source = ml.get("source")
        names_by_code = {d.code: d.name for d in depts if d.code}
        scores = {names_by_code[t["label"]]: t["confidence"] for t in ml.get("top_k", []) if t.get("label") in names_by_code}
        await _data(doc, "classify", label=label, confidence=confidence, source=source)

        # 4. Dərkənar draft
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
            add_event(db, doc.id, "Sistem", f"Dərkənar qaralaması alınmadı: {e}")
        await _data(doc, "derkenar", derkenar=draft, executor=executor.name if executor else None)

        latency = int((time.perf_counter() - t0) * 1000)
        db.add(RoutingDecision(
            document_id=doc.id, suggested_department_id=dept.id, confidence=confidence,
            per_department_scores=scores, votes=[], source=source, evidence=evidence, derkenar_draft=draft,
            model_name=f"router {ml.get('model_version', '')}".strip(), latency_ms=latency,
        ))
        pct = round(confidence * 100)
        if note is None and ml.get("needs_review") is False:
            doc.status = "routed"
            db.add(Assignment(document_id=doc.id, department_id=dept.id,
                              executor_id=executor.id if executor else None,
                              derkenar_text=draft or "", decided_by="ai"))
            add_event(db, doc.id, "AI", f"Avtomatik yönləndirildi: {dept.name} ({pct}%)")
        else:
            doc.status = "pending_review"
            add_event(db, doc.id, "AI", note or f"Təklif: {dept.name} — yoxlamaya göndərildi")
        doc.processing_step = "done"
        doc.error = None
        db.commit()
        db.refresh(doc)
        await hub.broadcast({"type": "document_routed", "document": serialize_document(doc, db)})
    except Exception as e:
        if not isinstance(e, AIUnavailable):
            log.exception("processing failed for document %s", doc_id)
            e = f"faylı oxumaq alınmadı: {type(e).__name__}"
        db.rollback()
        doc = db.get(Document, doc_id)
        if doc is None:
            return
        doc.status = "pending_review"
        doc.processing_step = "failed"
        doc.error = str(e)
        add_event(db, doc.id, "Sistem", f"AI emalı alınmadı ({e}) — insan yoxlamasına göndərildi")
        db.commit()
        db.refresh(doc)
        await hub.broadcast({"type": "document_routed", "document": serialize_document(doc, db)})
    finally:
        db.close()
