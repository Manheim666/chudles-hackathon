"""E-mail splitting: attachments become documents, a bare message becomes one text document.

Run from backend/:  .venv/Scripts/python -m tests.test_mail
"""
from email.message import EmailMessage

from app.mail import split_message

ALLOWED = {".pdf", ".jpg", ".png", ".docx", ".txt"}


def message(body: str, attachments=(), html: bool = False) -> bytes:
    m = EmailMessage()
    m["Subject"] = "Yataqxanada istilik"
    m["From"] = "Rauf <rauf@example.com>"
    m.set_content(body, subtype="html" if html else "plain")
    for name, data, maintype, subtype in attachments:
        m.add_attachment(data, maintype=maintype, subtype=subtype, filename=name)
    return m.as_bytes()


def run():
    subject, header, parts = split_message(message("Hörmətli rektor, istilik yoxdur."), ALLOWED)
    assert subject == "Yataqxanada istilik"
    assert len(parts) == 1 and parts[0].data is None
    assert "Kimdən: Rauf <rauf@example.com>" in parts[0].text and "istilik yoxdur" in parts[0].text

    raw = message("Ərizə əlavədədir.", [
        ("erize.pdf", b"%PDF-1.4 fake", "application", "pdf"),
        ("skan.png", b"\x89PNG fake", "image", "png"),
        ("virus.exe", b"MZ", "application", "octet-stream"),
    ])
    _, _, parts = split_message(raw, ALLOWED)
    assert [p.filename for p in parts] == ["erize.pdf", "skan.png"], "only allowed attachments, body skipped"
    assert parts[0].data == b"%PDF-1.4 fake"

    _, _, parts = split_message(message("Yalnız proqram faylı", [("a.exe", b"MZ", "application", "octet-stream")]), ALLOWED)
    assert len(parts) == 1 and parts[0].text, "no usable attachment: fall back to the body"

    _, _, parts = split_message(message("<p>Salam <b>dünya</b></p>", html=True), ALLOWED)
    body = parts[0].text.split("\n\n", 1)[1]
    assert "<" not in body and body == "Salam dünya", body

    _, _, parts = split_message(message("   "), ALLOWED)
    assert parts == [], "empty message gives no document"
    print("test_mail: ok")


if __name__ == "__main__":
    run()
