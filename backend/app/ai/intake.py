"""Turn an uploaded file into text and/or page images for the model.

Order of preference:
- .txt/.eml/.docx: plain text.
- .pdf: embedded text if the PDF is digital; if it is a scan (no text layer),
  render pages to images with pdf2image + Poppler, or else take the embedded page images.
- .jpg/.png: the image itself.
Images are read by Tesseract OCR (`aze` pack) first; the pipeline asks the vision model
page by page only when the OCR text does not look readable.
"""
import base64
import email
import importlib.util
import io
import logging
import re
from dataclasses import dataclass, field
from email import policy
from pathlib import Path

from ..config import settings

log = logging.getLogger(__name__)
IMAGE_EXT = {".jpg", ".jpeg", ".png", ".webp"}
TEXT_EXT = {".txt", ".md"}
MAX_PAGES = 4
MAX_IMAGE_SIDE = 1600


@dataclass
class Intake:
    text: str = ""
    images_b64: list[str] = field(default_factory=list)
    image_paths: list[Path] = field(default_factory=list)
    note: str = ""


def _b64(data: bytes) -> str:
    return base64.b64encode(data).decode("ascii")


def read_file(path: Path) -> Intake:
    ext = path.suffix.lower()
    if ext in TEXT_EXT:
        return Intake(text=path.read_text(encoding="utf-8", errors="replace"))
    if ext == ".eml":
        msg = email.message_from_bytes(path.read_bytes(), policy=policy.default)
        body = msg.get_body(preferencelist=("plain", "html"))
        text = body.get_content() if body else ""
        header = f"Mövzu: {msg.get('subject', '')}\nKimdən: {msg.get('from', '')}\n\n"
        return Intake(text=header + text)
    if ext == ".docx":
        import docx  # python-docx

        d = docx.Document(str(path))
        parts = [p.text for p in d.paragraphs]
        for table in d.tables:
            for row in table.rows:
                parts.append(" | ".join(c.text for c in row.cells))
        return Intake(text="\n".join(p for p in parts if p.strip()))
    if ext == ".pdf":
        from pypdf import PdfReader

        reader = PdfReader(str(path))
        text = "\n".join((page.extract_text() or "") for page in reader.pages[:MAX_PAGES]).strip()
        if len(text) > 40:
            return Intake(text=text)
        try:
            from pdf2image import convert_from_path
        except ImportError:
            return _embedded_page_images(path, reader)
        imgs = convert_from_path(str(path), dpi=150, first_page=1, last_page=MAX_PAGES)
        out = Intake()
        for i, img in enumerate(imgs):
            p = path.with_name(f"{path.stem}_p{i + 1}.png")
            img.save(p, "PNG")
            out.image_paths.append(p)
            out.images_b64.append(_b64(p.read_bytes()))
        return out
    if ext in IMAGE_EXT:
        return Intake(images_b64=[_b64(path.read_bytes())], image_paths=[path])
    return Intake(note=f"Dəstəklənməyən fayl növü: {ext}")


def _as_png(image) -> bytes:
    image = image.convert("L" if image.mode in ("1", "L", "LA", "I", "I;16") else "RGB")
    image.thumbnail((MAX_IMAGE_SIDE, MAX_IMAGE_SIDE))
    buf = io.BytesIO()
    image.save(buf, "PNG")
    return buf.getvalue()


def _page_images(page) -> list[tuple[str, bytes]]:
    if importlib.util.find_spec("PIL") is None:
        return _jpeg_page_images(page)
    found = []
    try:
        count = len(page.images)
    except Exception as e:
        log.warning("page images could not be listed: %r", e)
        return _jpeg_page_images(page)
    for i in range(count):
        try:
            found.append((".png", _as_png(page.images[i].image)))
        except Exception as e:
            log.warning("page image %s skipped: %r", i, e)
    return found or _jpeg_page_images(page)


def _jpeg_page_images(page) -> list[tuple[str, bytes]]:
    resources = page.get("/Resources")
    xobjects = resources.get_object().get("/XObject") if resources else None
    found = []
    for ref in (xobjects.get_object().values() if xobjects else []):
        obj = ref.get_object()
        filters = obj.get("/Filter")
        filters = filters if isinstance(filters, list) else [filters]
        if obj.get("/Subtype") == "/Image" and filters == ["/DCTDecode"]:
            found.append((".jpg", obj.get_data()))
    return found


def _embedded_page_images(path: Path, reader) -> Intake:
    """Scanned PDFs keep each page as an embedded image; without Pillow only JPEG pages can be passed on."""
    out = Intake()
    for i, page in enumerate(reader.pages[:MAX_PAGES]):
        images = [im for im in _page_images(page) if im[0] in IMAGE_EXT]
        if not images:
            continue
        ext, data = max(images, key=lambda im: len(im[1]))
        p = path.with_name(f"{path.stem}_p{i + 1}{ext}")
        p.write_bytes(data)
        out.image_paths.append(p)
        out.images_b64.append(_b64(data))
    if not out.images_b64:
        out.note = "Skan edilmiş PDF: səhifə şəkilləri çıxarıla bilmədi"
    return out


def tesseract_ocr(paths: list[Path]) -> str | None:
    try:
        import pytesseract
        from PIL import Image
    except ImportError:
        log.warning("Tesseract OCR skipped: pytesseract or Pillow is not installed")
        return None
    pytesseract.pytesseract.tesseract_cmd = settings.tesseract_cmd
    try:
        text = "\n".join(pytesseract.image_to_string(Image.open(p), lang="aze+eng") for p in paths)
    except Exception as e:
        log.warning("Tesseract OCR failed: %r", e)
        return None
    return text.strip() or None


def looks_readable(text: str | None) -> bool:
    words = re.findall(r"[^\W\d_]{3,}", text or "")
    letters = len(re.sub(r"\s", "", text or ""))
    return len(words) >= 15 and sum(map(len, words)) >= 0.6 * letters
