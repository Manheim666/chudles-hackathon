"""Pipeline test with Ollama replaced by a stub and the ML service by tests/fake_ml.py (test-only).

Run from backend/:  .venv/Scripts/python -m tests.test_pipeline
Checks: ML routed -> auto-routed, needs_review -> review queue, ML down -> review queue with the
step-2 department suggested, unknown label -> review queue, model down -> review queue with error.
"""
import asyncio
import dataclasses
import os
import tempfile

from tests import fake_ml

os.environ["DATABASE_URL"] = "sqlite:///" + os.path.join(tempfile.mkdtemp(), "test.db").replace("\\", "/")
os.environ["ML_URL"] = f"http://127.0.0.1:{fake_ml.start()}"

from app.ai import pipeline  # noqa: E402
from app.ai.ollama_client import AIUnavailable  # noqa: E402
from app.db import SessionLocal  # noqa: E402
from app.models import AuditEvent, Document  # noqa: E402
from app.seed import seed  # noqa: E402

UMUMI, MALIYYE = "Ümumi şöbə", "Maliyyə departamenti"


def make_stub(main_dept: str = MALIYYE, fail: bool = False):
    async def chat_json(messages, schema, **kw):
        if fail:
            raise AIUnavailable("stub: down")
        return {"doc_type": "Şikayət", "subject": "Dam sızması", "sender": "Test", "outgoing_number": None,
                "doc_date": "2026-12-17", "deadline": "2026-12-25", "summary": "Damdan su sızır.",
                "department": main_dept, "evidence": ["su sızması", "Təmir"], "urgency": "Təcili"}

    async def chat(messages, **kw):
        return "E. Babayev — dam örtüyünü yoxlayıb təmir edin."

    return chat_json, chat


def new_doc(text: str) -> int:
    db = SessionLocal()
    d = Document(intake_number=f"T-{os.urandom(3).hex()}", text=text, status="processing")
    db.add(d)
    db.commit()
    i = d.id
    db.close()
    return i


async def run(doc_id, chat_json, chat):
    pipeline.chat_json, pipeline.chat = chat_json, chat
    await pipeline.process(doc_id)
    db = SessionLocal()
    d = db.get(Document, doc_id)
    dec = d.decision
    last_event = db.query(AuditEvent).filter_by(document_id=doc_id).order_by(AuditEvent.id.desc()).first().text
    out = dict(status=d.status, error=d.error, assigned=bool(d.assignment), last_event=last_event,
               dept=dec.suggested_department.name if dec else None, confidence=dec.confidence if dec else None,
               source=dec.source if dec else None, model=dec.model_name if dec else None,
               scores=dec.per_department_scores if dec else None, draft=dec.derkenar_draft if dec else None)
    db.close()
    return out


async def main():
    seed(reset=True)
    text = "Hörmətli rektor, 2 saylı korpusda su sızması var. Təmir işlərinin aparılmasını xahiş edirik."
    ok_reply = dict(fake_ml.reply["classify"])

    r = await run(new_doc(text), *make_stub())
    assert r["status"] == "routed" and r["assigned"] and r["dept"] == UMUMI, r
    assert r["confidence"] == 0.93 and r["source"] == "classifier" and r["model"] == "router fake" and r["draft"], r
    assert r["scores"] == {UMUMI: 0.61, MALIYYE: 0.2}, r
    print("ok  ML sure -> auto-routed to the taxonomy department, router model stored")

    fake_ml.reply["classify"] = {**ok_reply, "needs_review": True, "source": "llm", "confidence": 0.55}
    r = await run(new_doc(text), *make_stub())
    assert r["status"] == "pending_review" and not r["assigned"] and r["dept"] == UMUMI and r["source"] == "llm", r
    assert r["last_event"] == f"Təklif: {UMUMI} — yoxlamaya göndərildi", r
    print("ok  needs_review -> review queue with ML suggestion")

    fake_ml.reply["classify"] = {**ok_reply, "label": "YOXDUR"}
    r = await run(new_doc(text), *make_stub())
    assert r["status"] == "pending_review" and r["dept"] == MALIYYE and "naməlum" in r["last_event"], r
    print("ok  unknown label -> review queue, extraction department suggested")

    fake_ml.reply["classify"] = ok_reply
    real = pipeline.settings
    pipeline.settings = dataclasses.replace(real, ml_url="http://127.0.0.1:9")
    try:
        r = await run(new_doc(text), *make_stub())
    finally:
        pipeline.settings = real
    assert r["status"] == "pending_review" and r["dept"] == MALIYYE and r["error"] is None, r
    assert r["last_event"] == "ML xidməti cavab vermədi — yoxlamaya göndərildi", r
    print("ok  ML down -> review queue, no crash")

    fake_ml.reply["status"] = 500
    r = await run(new_doc(text), *make_stub())
    fake_ml.reply["status"] = 200
    assert r["status"] == "pending_review" and "cavab vermədi" in r["last_event"], r
    print("ok  ML error 500 -> review queue")

    r = await run(new_doc(text), *make_stub(fail=True))
    assert r["status"] == "pending_review" and r["confidence"] is None and "stub" in r["error"], r
    print("ok  model down -> review queue with error, no crash")


if __name__ == "__main__":
    asyncio.run(main())
