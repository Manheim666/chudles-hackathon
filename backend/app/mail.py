"""Read unread mail over IMAP and split each message into document parts.

Only the configured folder (INBOX by default) is read, so whatever the mail provider
already filed as spam never arrives. Messages are fetched with BODY.PEEK so they stay
unread until the caller has turned them into documents and calls mark_seen.
"""
import email
import imaplib
import re
from dataclasses import dataclass
from email import policy
from pathlib import Path

from .config import settings


@dataclass
class Part:
    filename: str | None = None
    data: bytes | None = None
    text: str | None = None


def configured() -> bool:
    return bool(settings.imap_host and settings.imap_user and settings.imap_password)


def split_message(raw: bytes, allowed: set[str]) -> tuple[str, str, list[Part]]:
    """(subject, header line, parts): one part per allowed attachment, or the body text when there is none."""
    msg = email.message_from_bytes(raw, policy=policy.default)
    subject = str(msg.get("subject", "") or "").strip()
    header = f"Mövzu: {subject}\nKimdən: {msg.get('from', '')}"
    parts = []
    for att in msg.iter_attachments():
        name = att.get_filename() or ""
        data = att.get_payload(decode=True)
        if Path(name).suffix.lower() in allowed and data:
            parts.append(Part(filename=name, data=data))
    if not parts:
        body = msg.get_body(preferencelist=("plain", "html"))
        text = body.get_content() if body else ""
        if body and body.get_content_subtype() == "html":
            text = re.sub(r"<[^>]+>", " ", text)
        text = re.sub(r"[ \t]+", " ", text).strip()
        if text:
            parts.append(Part(text=f"{header}\n\n{text}"))
    return subject, header, parts


def _connect() -> imaplib.IMAP4_SSL:
    box = imaplib.IMAP4_SSL(settings.imap_host, settings.imap_port)
    box.login(settings.imap_user, settings.imap_password)
    box.select(settings.imap_folder)
    return box


def fetch_unseen() -> list[tuple[bytes, bytes]]:
    """(uid, raw message) for unread mail, oldest first, at most imap_limit per call."""
    with _connect() as box:
        _, data = box.uid("search", None, "UNSEEN")
        out = []
        for uid in data[0].split()[: settings.imap_limit]:
            _, got = box.uid("fetch", uid, "(BODY.PEEK[])")
            if got and isinstance(got[0], tuple):
                out.append((uid, got[0][1]))
        return out


def mark_seen(uids: list[bytes]) -> None:
    if not uids:
        return
    with _connect() as box:
        box.uid("store", b",".join(uids), "+FLAGS", r"(\Seen)")
