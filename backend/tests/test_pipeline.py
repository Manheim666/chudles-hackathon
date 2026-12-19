"""Pipeline test with Ollama replaced by a stub (test-only; the product never fakes AI output).

Run from backend/:  .venv/Scripts/python -m tests.test_pipeline
Checks: schema enum built from the DB, vote-share confidence, threshold routing,
dərkənar draft stored, and graceful fallback when the model is unavailable.
"""
import asyncio
import os
import tempfile

os.environ["DATABASE_URL"] = "sqlite:///" + os.path.join(tempfile.mkdtemp(), "test.db").replace("\\", "/")

from app.ai import pipeline  # noqa: E402
from app.ai.ollama_client import AIUnavailable  # noqa: E402
from app.db import SessionLocal  # noqa: E402
from app.models import Document  # noqa: E402
from app.seed import seed  # noqa: E402


def make_stub(votes: list[str], main_dept: str = "Təsərrüfat", fail: bool = False):
    it = iter(votes)
    seen_enums = []

    async def chat_json(messages, schema, **kw):
        if fail:
            raise AIUnavailable("stub: down")
        seen_enums.append(schema["properties"]["department"]["enum"])
        if "doc_type" in schema["properties"]:
            return {"doc_type": "Şikayət", "subject": "Dam sızması", "sender": "Test", "outgoing_number": None,
                    "doc_date": "2026-12-17", "deadline": "2026-12-25", "summary": "Damdan su sızır.",
                    "department": main_dept, "evidence": ["su sızması", "Təmir"], "urgency": "Təcili"}
        return {"department": next(it)}

    async def chat(messages, **kw):
        return "E. Babayev — dam örtüyünü yoxlayıb təmir edin."

    return chat_json, chat, seen_enums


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
    out = (d.status, d.decision.confidence if d.decision else None, d.error, d.title, d.urgency,
           d.decision.derkenar_draft if d.decision else None, bool(d.assignment))
    db.close()
    return out


async def main():
    seed(reset=True)
    text = "Hörmətli rektor, 2 saylı korpusda su sızması var. Təmir işlərinin aparılmasını xahiş edirik."

    cj, c, enums = make_stub(["Təsərrüfat"] * 5)
    status, conf, err, title, urg, draft, assigned = await run(new_doc(text), cj, c)
    assert status == "routed" and conf == 1.0 and assigned and draft and title == "Dam sızması" and urg == "Təcili", (status, conf)
    assert "Təsərrüfat" in enums[0] and len(enums[0]) == 7
    print("ok  5/5 votes -> auto-routed, dərkənar stored")

    cj, c, _ = make_stub(["Təsərrüfat", "Maliyyə", "Təsərrüfat", "Maliyyə", "Təsərrüfat"])
    status, conf, *_ = await run(new_doc(text), cj, c)
    assert status == "pending_review" and abs(conf - 0.6) < 1e-9, (status, conf)
    print("ok  3/5 votes -> review queue, confidence 0.6")

    cj, c, _ = make_stub([], fail=True)
    status, conf, err, *_ = await run(new_doc(text), cj, c)
    assert status == "pending_review" and conf is None and "stub" in err, (status, err)
    print("ok  model down -> review queue with error, no crash")


if __name__ == "__main__":
    asyncio.run(main())
