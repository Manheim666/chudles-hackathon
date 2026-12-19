"""Document processing pipeline: read -> extract+classify -> vote -> dərkənar -> route.

Runs in one background worker so the laptop's model handles one document at a
time (Ollama would queue parallel requests anyway).

Confidence (MVP): an LLM gives no calibrated probability, so we ask the same
department-only question k times at a higher temperature (0.7) and count the
answers. If 4 of 5 runs say "Maliyyə", confidence is 0.8. That is a vote
share, not a probability; the UI words it that way.
"""
import asyncio
import logging
import time
from collections import Counter
from pathlib import Path

from ..config import settings
from ..db import SessionLocal
from ..models import Assignment, Department, Document, RoutingDecision
from ..services import active_departments, add_event, get_threshold, parse_date, serialize_document
from ..ws import hub
from . import intake, prompts
from .ollama_client import AIUnavailable, chat, chat_json

log = logging.getLogger(__name__)
MAX_CHARS = 12000

_queue: asyncio.Queue[int] = asyncio.Queue()


def enqueue(doc_id: int) -> None:
    _queue.put_nowait(doc_id)


async def worker() -> None:
    while True:
        doc_id = await _queue.get()
        try:
            await process(doc_id)
        except Exception:  # never let one bad document kill the worker
            log.exception("processing failed for document %s", doc_id)
        finally:
            _queue.task_done()


async def _step(db, doc: Document, step: str) -> None:
    doc.processing_step = step
    db.commit()
    await hub.broadcast({"type": "processing_step", "document_id": doc.id, "step": step})


async def _data(doc: Document, step: str, **data) -> None:
    """Partial results as they happen, so the UI can show the model's work live (real values only)."""
    await hub.broadcast({"type": "processing_data", "document_id": doc.id, "step": step, "data": data})


def _user_message(text: str, images: list[str]) -> dict:
    if text:
        return {"role": "user", "content": f"Sənəd:\n\n{text[:MAX_CHARS]}"}
    return {
        "role": "user",
        "content": "Şəkildəki sənədi diqqətlə oxu. full_text sahəsinə sənədin tam mətnini köçür.",
        "images": images,
    }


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
        if not doc.text and doc.file_path:
            got = await asyncio.to_thread(intake.read_file, Path(doc.file_path))
            doc.text, images, image_paths = got.text, got.images_b64, got.image_paths
            if got.note:
                add_event(db, doc.id, "Sistem", got.note)
            db.commit()
        if not doc.text and not images:
            raise AIUnavailable("Sənəddən mətn çıxarmaq mümkün olmadı")
        await _data(doc, "ocr", text=(doc.text or "")[:MAX_CHARS], is_image=bool(images))

        # 2. Extraction + classification in one structured call
        await _step(db, doc, "extract")
        system = {"role": "system", "content": prompts.system_prompt(depts)}
        schema = prompts.extraction_schema(names)
        if images:
            schema["properties"]["full_text"] = {"type": "string"}
            schema["required"].append("full_text")
        try:
            main = await chat_json([system, _user_message(doc.text, images)], schema,
                                   temperature=settings.main_temperature)
        except AIUnavailable:
            if not images:
                raise
            # Model build may not accept images: fall back to Tesseract and send text only.
            ocr = await asyncio.to_thread(intake.tesseract_ocr, image_paths)
            if not ocr:
                raise
            doc.text, images = ocr, []
            add_event(db, doc.id, "Sistem", "Model şəkli oxuya bilmədi, Tesseract OCR istifadə olundu")
            schema = prompts.extraction_schema(names)
            main = await chat_json([system, _user_message(doc.text, [])], schema,
                                   temperature=settings.main_temperature)
        if main.get("department") not in names:
            raise AIUnavailable("Model naməlum şöbə qaytardı")
        if images and main.get("full_text"):
            doc.text = main["full_text"]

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

        # 3. Votes for confidence
        await _step(db, doc, "classify")
        vote_msgs = [
            system,
            _user_message(doc.text, images),
            {"role": "user", "content": prompts.VOTE_INSTRUCTION},
        ]
        votes: list[str] = []
        for i in range(settings.votes_k):
            try:
                v = await chat_json(vote_msgs, prompts.vote_schema(names),
                                    temperature=settings.vote_temperature, num_predict=40)
            except AIUnavailable:
                await _data(doc, "classify", index=i, k=settings.votes_k, vote=None)
                continue
            got_vote = v.get("department") if v.get("department") in names else None
            if got_vote:
                votes.append(got_vote)
            await _data(doc, "classify", index=i, k=settings.votes_k, vote=got_vote)
        final = main["department"]
        shares = {n: c / len(votes) for n, c in Counter(votes).items()} if votes else {}
        confidence = shares.get(final, 0.0)

        # 4. Dərkənar draft
        await _step(db, doc, "derkenar")
        dept: Department = next(d for d in depts if d.name == final)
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
            per_department_scores=shares, votes=votes, evidence=evidence, derkenar_draft=draft,
            model_name=settings.model_name, latency_ms=latency,
        ))
        pct = round(confidence * 100)
        threshold = get_threshold(db)
        if votes and pct >= threshold:
            doc.status = "routed"
            db.add(Assignment(document_id=doc.id, department_id=dept.id,
                              executor_id=executor.id if executor else None,
                              derkenar_text=draft or "", decided_by="ai"))
            add_event(db, doc.id, "AI", f"Avtomatik yönləndirildi: {dept.name} ({len(votes)} səsdən {votes.count(final)}, {pct}%)")
        else:
            doc.status = "pending_review"
            add_event(db, doc.id, "AI", f"Təklif: {dept.name} ({pct}%, hədd {threshold}%) — yoxlamaya göndərildi")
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
