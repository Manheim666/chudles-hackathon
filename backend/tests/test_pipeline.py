"""Pipeline test with Ollama replaced by a stub and the ML service by tests/fake_ml.py (test-only).

Run from backend/:  .venv/Scripts/python -m tests.test_pipeline
Checks: ML routed -> auto-routed, needs_review -> review queue, ML down -> review queue with the
step-2 department suggested, unknown label -> review queue, model down -> review queue with error.
"""
import asyncio
import dataclasses
import os
import io
import tempfile
from pathlib import Path

from tests import fake_ml

os.environ["DATABASE_URL"] = "sqlite:///" + os.path.join(tempfile.mkdtemp(), "test.db").replace("\\", "/")
os.environ["ML_URL"] = f"http://127.0.0.1:{fake_ml.start()}"

from pypdf import PdfWriter  # noqa: E402
from pypdf.generic import DictionaryObject, NameObject, NumberObject, StreamObject  # noqa: E402

from app.ai import intake, pipeline  # noqa: E402
from app.routers import chat as chat_router  # noqa: E402
from app.ai.ollama_client import AIUnavailable  # noqa: E402
from app.db import SessionLocal  # noqa: E402
from app.models import AuditEvent, Document  # noqa: E402
from app.seed import seed  # noqa: E402

UMUMI, MALIYYE = "Ümumi şöbə", "Maliyyə departamenti"


def make_stub(main_dept: str = MALIYYE, fail: bool = False, fail_on_images: bool = False):
    async def chat_json(messages, schema, **kw):
        if fail or (fail_on_images and messages[-1].get("images")):
            raise AIUnavailable("stub: down")
        return {"doc_type": "Şikayət", "subject": "Dam sızması", "sender": "Test", "outgoing_number": None,
                "doc_date": "2026-12-17", "deadline": "2026-12-25", "summary": "Damdan su sızır.",
                "department": main_dept, "evidence": ["su sızması", "Təmir"], "urgency": "Təcili"}

    async def chat(messages, **kw):
        return "E. Babayev — dam örtüyünü yoxlayıb təmir edin."

    return chat_json, chat


SCAN_JPEG = (Path(__file__).parent.parent / "app" / "seed_assets" / "skan_yataqxana.jpg").read_bytes()


def scanned_pdf(folder: Path) -> Path:
    writer = PdfWriter()
    page = writer.add_blank_page(200, 200)
    image = StreamObject()
    image._data = SCAN_JPEG
    image.update({NameObject("/Type"): NameObject("/XObject"), NameObject("/Subtype"): NameObject("/Image"),
                  NameObject("/Width"): NumberObject(10), NameObject("/Height"): NumberObject(10),
                  NameObject("/ColorSpace"): NameObject("/DeviceRGB"), NameObject("/BitsPerComponent"): NumberObject(8),
                  NameObject("/Filter"): NameObject("/DCTDecode")})
    page[NameObject("/Resources")] = DictionaryObject(
        {NameObject("/XObject"): DictionaryObject({NameObject("/Im0"): writer._add_object(image)})})
    buf = io.BytesIO()
    writer.write(buf)
    path = folder / f"{os.urandom(4).hex()}.pdf"
    path.write_bytes(buf.getvalue())
    return path


def new_doc(text: str, file_path: Path | None = None) -> int:
    db = SessionLocal()
    d = Document(intake_number=f"T-{os.urandom(3).hex()}", text=text, status="processing",
                 file_path=str(file_path) if file_path else None)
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

    folder = Path(tempfile.mkdtemp())
    pdf = scanned_pdf(folder)
    got = intake.read_file(pdf)
    assert got.text == "" and len(got.images_b64) == 1 and got.image_paths[0].read_bytes() == SCAN_JPEG, got.note
    assert got.image_paths[0].name == f"{pdf.stem}_p1.jpg", got.image_paths
    print("ok  scanned PDF without pdf2image: embedded JPEG page image goes to the model")

    real_ocr = intake.tesseract_ocr
    intake.tesseract_ocr = lambda paths: None
    try:
        r = await run(new_doc("", scanned_pdf(folder)), *make_stub(fail_on_images=True))
    finally:
        intake.tesseract_ocr = real_ocr
    assert r["status"] == "pending_review" and "şəkli oxuya bilmədi" in r["error"], r
    assert "mətn çıxarmaq" not in r["error"], r
    print("ok  vision model fails on a scan, no Tesseract -> error says the image could not be read")

    intake.tesseract_ocr = lambda paths: "Hörmətli rektor, yataqxanada istilik yoxdur, təmir xahiş edirik."
    try:
        r = await run(new_doc("", scanned_pdf(folder)), *make_stub(fail_on_images=True))
    finally:
        intake.tesseract_ocr = real_ocr
    assert r["status"] == "routed" and r["dept"] == UMUMI, r
    print("ok  vision model fails on a scan -> Tesseract text is classified")

    assert pipeline.ML_TIMEOUT_S == 90 and chat_router.CHAT_TIMEOUT_S == 150
    print("ok  timeouts: ML classify 90 s, chat proxy 150 s")

    await check_cancel(text)


async def check_cancel(text: str):
    started = asyncio.Event()

    async def slow_chat_json(messages, schema, **kw):
        started.set()
        await asyncio.sleep(60)

    pipeline.chat_json = slow_chat_json
    worker = asyncio.create_task(pipeline.worker())
    running, waiting = new_doc(text), new_doc(text)
    pipeline.enqueue(running)
    pipeline.enqueue(waiting)
    await asyncio.wait_for(started.wait(), 5)
    assert await pipeline.cancel(waiting) is True
    assert await pipeline.cancel(running) is True
    assert await pipeline.cancel(running) is False
    assert not worker.done(), "cancelling a document must not stop the worker"

    pipeline.chat_json, pipeline.chat = make_stub()
    after = new_doc(text)
    pipeline.enqueue(after)
    await asyncio.wait_for(pipeline._queue.join(), 10)
    db = SessionLocal()
    assert db.get(Document, after).status == "routed"
    assert db.get(Document, waiting).processing_step is None, "a cancelled queued document is skipped"
    db.close()
    worker.cancel()
    print("ok  cancel: running and queued documents stop, the worker keeps going")


if __name__ == "__main__":
    asyncio.run(main())
