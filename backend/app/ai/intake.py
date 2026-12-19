"""Turn an uploaded file into text and/or page images for the model.

Order of preference:
- .txt/.eml/.docx: plain text.
- .pdf: embedded text if the PDF is digital; if it is a scan (no text layer),
  render pages to images (needs pdf2image + Poppler).
- .jpg/.png: send the image itself; Gemma 4 reads images. If the model build
  can't, the pipeline falls back to Tesseract OCR (needs the `aze` pack).
"""
import base64
import email
from dataclasses import dataclass, field
from email import policy
from pathlib import Path

IMAGE_EXT = {".jpg", ".jpeg", ".png", ".webp"}
TEXT_EXT = {".txt", ".md"}
MAX_PAGES = 4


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
            return Intake(note="Skan edilmiş PDF: pdf2image quraşdırılmayıb, mətn çıxarılmadı")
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


def tesseract_ocr(paths: list[Path]) -> str | None:
    """Fallback OCR. Returns None when Tesseract isn't available."""
    try:
        import pytesseract
        from PIL import Image
    except ImportError:
        return None
    try:
        return "\n".join(pytesseract.image_to_string(Image.open(p), lang="aze") for p in paths)
    except Exception:
        return None
