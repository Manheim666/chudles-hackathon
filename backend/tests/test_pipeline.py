"""Pipeline test with Ollama replaced by a stub and the ML service by tests/fake_ml.py (test-only).

Run from backend/:  .venv/Scripts/python -m tests.test_pipeline
Checks: ML routed -> auto-routed before the LLM steps, needs_review -> review queue, ML down -> review queue
with the extraction department suggested, unknown label -> review queue, model down -> still routed by the ML
service, both down -> review queue with error; scans: confident Tesseract text -> classified as text,
handwriting -> page images go to the ML service and to the extraction model.
"""
import asyncio
import dataclasses
import os
import io
import tempfile
import zlib
from pathlib import Path

from tests import fake_ml

os.environ["DATABASE_URL"] = "sqlite:///" + os.path.join(tempfile.mkdtemp(), "test.db").replace("\\", "/")
os.environ["ML_URL"] = f"http://127.0.0.1:{fake_ml.start()}"

from pypdf import PdfWriter  # noqa: E402
from pypdf.generic import BooleanObject, DictionaryObject, NameObject, NumberObject, StreamObject  # noqa: E402
from PIL import Image, ImageDraw, ImageFont  # noqa: E402

from app.ai import intake, pipeline  # noqa: E402
from app.routers import chat as chat_router  # noqa: E402
from app.ai.ollama_client import AIUnavailable  # noqa: E402
from app.db import SessionLocal  # noqa: E402
from app.models import AppConfig, AuditEvent, Document  # noqa: E402
from app.seed import seed  # noqa: E402

UMUMI, MALIYYE = "Ümumi şöbə", "Maliyyə departamenti"


extraction_calls: list[dict] = []


def make_stub(main_dept: str = MALIYYE, fail: bool = False):
    async def chat_json(messages, schema, **kw):
        extraction_calls.append({"images": len(messages[-1].get("images") or []), "status": status_now()})
        if fail:
            raise AIUnavailable("stub: down")
        return {"doc_type": "Şikayət", "subject": "Dam sızması", "sender": "Test", "outgoing_number": None,
                "doc_date": "2026-12-17", "deadline": "2026-12-25", "summary": "Damdan su sızır.",
                "department": main_dept, "evidence": ["su sızması", "Təmir"], "urgency": "Təcili"}

    async def chat(messages, **kw):
        return "M. Abbaszadə — dam örtüyünü yoxlayıb təmir edin."

    return chat_json, chat


current_doc: list[int] = [0]


def set_config(**values):
    db = SessionLocal()
    db.query(AppConfig).delete()
    db.add_all([AppConfig(key=k, value=v) for k, v in values.items()])
    db.commit()
    db.close()


def status_now() -> str:
    db = SessionLocal()
    status = db.get(Document, current_doc[0]).status
    db.close()
    return status


SCAN_JPEG = (Path(__file__).parent.parent / "app" / "seed_assets" / "skan_yataqxana.jpg").read_bytes()


def jpeg_page() -> dict:
    with Image.open(io.BytesIO(SCAN_JPEG)) as im:
        size, mode = im.size, im.mode
    return dict(data=SCAN_JPEG, size=size, filter="/DCTDecode", colorspace="/DeviceRGB" if mode == "RGB" else "/DeviceGray", bits=8)


def flate_page(image: Image.Image) -> dict:
    gray = image.convert("L")
    return dict(data=zlib.compress(gray.tobytes()), size=gray.size, filter="/FlateDecode", colorspace="/DeviceGray", bits=8)


def ccitt_page(image: Image.Image) -> dict:
    bw = image.convert("1")
    buf = io.BytesIO()
    bw.save(buf, "TIFF", compression="group4")
    with Image.open(buf) as tif:
        offset, length = tif.tag_v2[273][0], tif.tag_v2[279][0]
    params = DictionaryObject({NameObject("/K"): NumberObject(-1), NameObject("/Columns"): NumberObject(bw.width),
                               NameObject("/Rows"): NumberObject(bw.height), NameObject("/BlackIs1"): BooleanObject(True)})
    return dict(data=buf.getvalue()[offset:offset + length], size=bw.size, filter="/CCITTFaxDecode",
                colorspace="/DeviceGray", bits=1, params=params)


def letter_image(text: str) -> Image.Image:
    fonts = [Path(f) for f in ("C:/Windows/Fonts/arial.ttf", "/usr/share/fonts/TTF/DejaVuSans.ttf",
                               "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", "/Library/Fonts/Arial.ttf")]
    font_file = next((f for f in fonts if f.exists()), None)
    font = ImageFont.truetype(str(font_file), 28) if font_file else ImageFont.load_default(size=28)
    image = Image.new("L", (1400, 60 + 44 * len(text.splitlines())), 255)
    ImageDraw.Draw(image).multiline_text((40, 30), text, fill=0, font=font, spacing=14)
    return image


def scanned_pdf(folder: Path, page_image: dict | None = None) -> Path:
    page_image = page_image or jpeg_page()
    writer = PdfWriter()
    page = writer.add_blank_page(200, 200)
    image = StreamObject()
    image._data = page_image["data"]
    width, height = page_image["size"]
    image.update({NameObject("/Type"): NameObject("/XObject"), NameObject("/Subtype"): NameObject("/Image"),
                  NameObject("/Width"): NumberObject(width), NameObject("/Height"): NumberObject(height),
                  NameObject("/ColorSpace"): NameObject(page_image["colorspace"]),
                  NameObject("/BitsPerComponent"): NumberObject(page_image["bits"]),
                  NameObject("/Filter"): NameObject(page_image["filter"])})
    if "params" in page_image:
        image[NameObject("/DecodeParms")] = page_image["params"]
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
    current_doc[0] = doc_id
    extraction_calls.clear()
    fake_ml.requests.clear()
    await pipeline.process(doc_id)
    db = SessionLocal()
    d = db.get(Document, doc_id)
    dec = d.decision
    events = [e.text for e in db.query(AuditEvent).filter_by(document_id=doc_id).order_by(AuditEvent.id)]
    last_event = events[-1]
    out = dict(events=" | ".join(events), status=d.status, error=d.error, assigned=bool(d.assignment), last_event=last_event,
               dept=dec.suggested_department.name if dec else None, confidence=dec.confidence if dec else None,
               source=dec.source if dec else None, model=dec.model_name if dec else None,
               scores=dec.per_department_scores if dec else None, draft=dec.derkenar_draft if dec else None,
               assigned_derkenar=d.assignment.derkenar_text if d.assignment else None, step=d.processing_step,
               text=d.text)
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
    assert r["assigned_derkenar"] == r["draft"] and r["step"] == "done", r
    assert extraction_calls == [{"images": 0, "status": "routed"}], extraction_calls
    assert fake_ml.requests == [{"text": text, "images": []}], fake_ml.requests
    print("ok  ML sure -> routed before the LLM extraction starts, dərkənar filled in afterwards")

    fake_ml.reply["classify"] = {**ok_reply, "needs_review": True, "source": "llm", "confidence": 0.55}
    r = await run(new_doc(text), *make_stub())
    assert r["status"] == "pending_review" and not r["assigned"] and r["dept"] == UMUMI and r["source"] == "llm", r
    assert r["last_event"] == f"Təklif: {UMUMI} — yoxlamaya göndərildi", r
    print("ok  needs_review -> review queue with ML suggestion")

    fake_ml.reply["classify"] = ok_reply
    set_config(classifier_threshold=0.8, llm_threshold=0.95)
    await run(new_doc(text), *make_stub())
    assert fake_ml.requests == [{"text": text, "images": [], "classifier_threshold": 0.8, "llm_threshold": 0.95}], fake_ml.requests
    print("ok  thresholds chosen by the admin are sent with every classify call")

    set_config(auto_routing=False)
    r = await run(new_doc(text), *make_stub())
    assert r["status"] == "pending_review" and r["dept"] == UMUMI and not r["assigned"], r
    assert "avtomatik yönləndirmə söndürülüb" in r["events"], r
    print("ok  auto-routing off -> a sure ML answer still waits for the clerk")

    set_config(always_review=["UMUMI"])
    r = await run(new_doc(text), *make_stub())
    assert r["status"] == "pending_review" and "həmişə yoxlanılır" in r["events"], r
    set_config(always_review=["MALIYYE"])
    r = await run(new_doc(text), *make_stub())
    assert r["status"] == "routed", r
    print("ok  always-review department -> clerk; other departments still auto-routed")

    set_config(ai_fields=False)
    r = await run(new_doc(text), *make_stub())
    assert r["status"] == "routed" and r["step"] == "done" and extraction_calls == [], (r, extraction_calls)
    assert r["draft"] and r["assigned_derkenar"] == r["draft"] and "şablondan" in r["events"], r
    fake_ml.status_before, fake_ml.reply["status"] = fake_ml.reply["status"], 500
    r = await run(new_doc(text), *make_stub())
    fake_ml.reply["status"] = fake_ml.status_before
    assert r["status"] == "pending_review" and extraction_calls == [] and r["step"] == "failed", r
    set_config()
    print("ok  AI fields off -> no LLM extraction, template dərkənar; ML down still goes to review")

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
    assert r["status"] == "routed" and r["dept"] == UMUMI and "stub" in r["error"] and r["step"] == "done", r
    assert "Sahələr və dərkənar hazırlanmadı" in r["last_event"], r
    print("ok  model down, ML sure -> still routed, missing fields noted")

    real = pipeline.settings
    pipeline.settings = dataclasses.replace(real, ml_url="http://127.0.0.1:9")
    try:
        r = await run(new_doc(text), *make_stub(fail=True))
    finally:
        pipeline.settings = real
    assert r["status"] == "pending_review" and r["confidence"] is None and "stub" in r["error"], r
    print("ok  model and ML down -> review queue with error, no crash")

    await check_scans()

    assert pipeline.ML_TIMEOUT_S == 90 and chat_router.CHAT_TIMEOUT_S == 30
    print("ok  timeouts: ML classify 90 s, chat proxy 30 s")

    await check_cancel(text)


LETTER = """Hörmətli rektor, 2 saylı tələbə yataqxanasında istilik sistemi işləmir.
Otaqlarda temperatur çox aşağıdır və tələbələr xəstələnir.
Təmir işlərinin təcili aparılmasını xahiş edirik.
Hörmətlə, yataqxana sakinləri adından Rauf Məmmədov"""


async def with_ocr(ocr, doc_id, stub):
    real = intake.tesseract_ocr
    intake.tesseract_ocr = ocr
    try:
        return await run(doc_id, *stub)
    finally:
        intake.tesseract_ocr = real


def docx_with_image(folder: Path) -> Path:
    import docx

    image = folder / "page.png"
    letter_image(LETTER).save(image)
    d = docx.Document()
    d.add_picture(str(image))
    d.add_picture(str(image))
    path = folder / f"{os.urandom(4).hex()}.docx"
    d.save(path)
    return path


async def check_scans():
    folder = Path(tempfile.mkdtemp())
    for name, page_image in [("JPEG", jpeg_page()), ("Flate", flate_page(letter_image(LETTER))),
                             ("CCITT G4", ccitt_page(letter_image(LETTER)))]:
        pdf = scanned_pdf(folder, page_image)
        got = intake.read_file(pdf)
        assert got.text == "" and len(got.images_b64) == 1, (name, got.note)
        assert got.image_paths[0].name == f"{pdf.stem}_p1.png", got.image_paths
        with Image.open(got.image_paths[0]) as im:
            assert max(im.size) <= intake.MAX_IMAGE_SIDE, im.size
        print(f"ok  scanned PDF with a {name} page -> PNG page image")

    disguised = folder / "skan.docx"
    disguised.write_bytes(scanned_pdf(folder).read_bytes())
    assert len(intake.read_file(disguised).images_b64) == 1
    print("ok  a PDF saved as .docx is read as a PDF")

    got = intake.read_file(docx_with_image(folder))
    assert got.text == "" and len(got.images_b64) == 1 and got.image_paths[0].suffix == ".png", got
    print("ok  Word file holding only a photo -> one page image (duplicates dropped)")

    pdf = scanned_pdf(folder, flate_page(letter_image(LETTER)))
    r = await with_ocr(lambda paths: (LETTER, 91.0), new_doc("", pdf), make_stub())
    assert r["status"] == "routed" and r["dept"] == UMUMI, r
    assert fake_ml.requests == [{"text": LETTER, "images": []}] and extraction_calls[0]["images"] == 0, extraction_calls
    print("ok  confident Tesseract text -> classified as text")

    for name, ocr in [("handwriting", lambda paths: ("Ӝ ӂ ҹ ,. 1l", 35.0)), ("no Tesseract", lambda paths: None)]:
        r = await with_ocr(ocr, new_doc("", pdf), make_stub())
        sent = fake_ml.requests[0]
        assert sent["text"] == "" and len(sent["images"]) == 1, sent
        assert r["status"] == "routed" and r["dept"] == UMUMI and "əlyazma" in r["events"] and r["text"] == "", r
        assert extraction_calls[0]["images"] == 1, extraction_calls
        print(f"ok  {name} -> page images classified by the ML service, fields read from the image, OCR noise not kept")

    sure = fake_ml.reply["classify"]
    fake_ml.reply["classify"] = {**sure, "label": None, "source": "llm", "needs_review": True, "confidence": 0.0}
    try:
        r = await with_ocr(lambda paths: None, new_doc("", pdf), make_stub())
    finally:
        fake_ml.reply["classify"] = sure
    assert r["status"] == "pending_review" and r["dept"] == MALIYYE and "təyin edə bilmədi" in r["last_event"], r
    print("ok  vision model unsure -> review queue, extraction department suggested")

    real = intake.tesseract_ocr(intake.read_file(scanned_pdf(folder, flate_page(letter_image(LETTER)))).image_paths)
    if real is None:
        print("skip real Tesseract check: Tesseract with the aze pack is not available here")
    else:
        assert real[1] >= intake.OCR_MIN_CONFIDENCE and "yataqxana" in real[0].lower(), real
        print(f"ok  real Tesseract reads the Azerbaijani letter from a Flate scan (confidence {real[1]:.0f})")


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
