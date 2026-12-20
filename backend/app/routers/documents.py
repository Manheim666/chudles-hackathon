import asyncio
import imaplib
import time
import uuid
from collections import defaultdict, deque
from pathlib import Path

from fastapi import APIRouter, Depends, File, Form, Header, HTTPException, Request, UploadFile
from fastapi.responses import FileResponse
from pydantic import BaseModel
from sqlalchemy import delete, or_, select
from sqlalchemy.orm import Session

from ..ai import pipeline, prompts
from ..ai.ollama_client import AIUnavailable, chat
from .. import mail
from ..config import settings
from ..db import get_db
from ..models import Assignment, Correction, Department, Document, Executor, User
from ..services import add_event, next_intake_number, serialize_document
from ..ws import hub
from .auth import decode_token, require_user

router = APIRouter(prefix="/documents", tags=["documents"])
staff = [Depends(require_user)]

ALLOWED = {".pdf", ".jpg", ".jpeg", ".png", ".webp", ".docx", ".txt", ".eml"}
SOURCES = {"email": "e-poçt", "scanner": "skaner", "eds": "elektron sənəd sistemi", "upload": "kompüterdən yükləmə",
           "phone": "telefon", "lms": "tələbə portalı"}
MAX_UPLOAD_MB = 10
MAX_TEXT_CHARS = 200_000
PUBLIC_UPLOADS_PER_MINUTE = 20
_uploaded_at: dict[str, deque[float]] = defaultdict(deque)


def _too_many_uploads(ip: str) -> bool:
    now = time.monotonic()
    times = _uploaded_at[ip]
    while times and now - times[0] >= 60:
        times.popleft()
    if len(times) >= PUBLIC_UPLOADS_PER_MINUTE:
        return True
    times.append(now)
    return False


def _not_processing(doc: Document) -> None:
    if doc.status == "processing":
        raise HTTPException(409, "AI hələ bu sənədi emal edir, bir az gözləyin")


def _get(db: Session, doc_id: int) -> Document:
    doc = db.get(Document, doc_id)
    if not doc:
        raise HTTPException(404, "Sənəd tapılmadı")
    return doc


@router.post("")
async def upload(
    request: Request,
    file: UploadFile | None = File(None),
    text: str | None = Form(None),
    source: str = Form("upload"),
    authorization: str = Header(default=""),
    db: Session = Depends(get_db),
):
    signed_in = bool(decode_token(authorization.removeprefix("Bearer ").strip()))
    if not signed_in and _too_many_uploads(request.client.host if request.client else ""):
        raise HTTPException(429, "Çox sənəd göndərdiniz. Bir dəqiqə sonra yenidən yoxlayın.")
    if not file and not (text and text.strip()):
        raise HTTPException(400, "Fayl və ya mətn göndərin")
    if text and len(text) > MAX_TEXT_CHARS:
        raise HTTPException(413, "Mətn çox uzundur.")
    if file and Path(file.filename or "").suffix.lower() not in ALLOWED:
        raise HTTPException(400, f"Dəstəklənməyən fayl növü: {Path(file.filename or '').suffix.lower() or 'naməlum'}")
    data = await file.read(MAX_UPLOAD_MB * 1024 * 1024 + 1) if file else None
    if data is not None and len(data) > MAX_UPLOAD_MB * 1024 * 1024:
        raise HTTPException(413, f"Fayl {MAX_UPLOAD_MB} MB-dan böyük ola bilməz.")
    doc = await _intake(db, source=source if source in SOURCES else "upload",
                        filename=file.filename if file else None, data=data, text=text)
    return {"id": doc.id, "intake_number": doc.intake_number}


async def _intake(db: Session, *, source: str, filename: str | None = None, data: bytes | None = None,
                  text: str | None = None, title: str | None = None, note: str | None = None) -> Document:
    """Store one incoming document, announce it and queue it for the AI. Shared by upload and e-mail."""
    doc = Document(intake_number=next_intake_number(db), source=source, status="processing", processing_step="queued")
    if data is not None:
        ext = Path(filename or "").suffix.lower()
        dest = settings.upload_dir / f"{uuid.uuid4().hex}{ext}"
        dest.write_bytes(data)
        doc.file_path = str(dest)
        doc.original_filename = filename
        doc.title = title or Path(filename or "sənəd").stem
    else:
        doc.text = text.strip()
        first = title or doc.text.splitlines()[0]
        doc.title = first if len(first) <= 70 else first[:70].rsplit(" ", 1)[0] + "…"
    db.add(doc)
    db.flush()
    add_event(db, doc.id, "Sistem", f"Sənəd qəbul edildi ({SOURCES.get(doc.source, doc.source)})")
    if note:
        add_event(db, doc.id, "Sistem", note.replace("\n", " · "))
    db.commit()
    db.refresh(doc)
    await hub.broadcast({"type": "document_received", "document": serialize_document(doc, db)})
    pipeline.enqueue(doc.id)
    return doc


_mail_lock = asyncio.Lock()


async def import_unread_mail(db: Session) -> dict:
    """Turn every unread message in the mailbox into documents, then mark those messages read.
    The lock keeps the button and the background check from importing the same message twice."""
    if not mail.configured():
        raise HTTPException(400, "E-poçt qoşulmayıb: backend/.env faylında IMAP ayarlarını doldurun")
    async with _mail_lock:
        try:
            messages = await asyncio.to_thread(mail.fetch_unseen)
        except (imaplib.IMAP4.error, OSError) as e:
            raise HTTPException(502, f"Poçt qutusuna qoşulmaq alınmadı: {e}")
        ids, skipped = [], 0
        for _, raw in messages:
            subject, header, parts = mail.split_message(raw, ALLOWED - {".eml"})
            skipped += not parts
            for p in parts:
                doc = await _intake(db, source="email", filename=p.filename, data=p.data, text=p.text,
                                    title=(subject or None) if p.text else None, note=header)
                ids.append(doc.id)
        try:
            await asyncio.to_thread(mail.mark_seen, [uid for uid, _ in messages])
        except (imaplib.IMAP4.error, OSError) as e:
            # shortcut: documents are already created, so these messages will be fetched again next time; add Message-ID dedup if this happens in practice
            raise HTTPException(502, f"Sənədlər əlavə olundu, amma məktublar oxunmuş işarələnmədi: {e}")
    return {"messages": len(messages), "documents": len(ids), "skipped": skipped}


@router.post("/fetch-email", dependencies=staff)
async def fetch_email(db: Session = Depends(get_db)):
    return await import_unread_mail(db)


@router.get("", dependencies=staff)
def list_documents(
    tab: str = "all",
    department: str | None = None,
    urgency: str | None = None,
    status: str | None = None,
    doc_type: str | None = None,
    sender_contains: str | None = None,
    q: str | None = None,
    limit: int = 200,
    db: Session = Depends(get_db),
):
    limit = min(max(limit, 1), 500)
    stmt = select(Document).order_by(Document.received_at.desc())
    if not department:
        stmt = stmt.limit(limit)
    if tab == "review":
        stmt = stmt.where(Document.status.in_(["pending_review", "processing"]))
    elif tab == "done":
        stmt = stmt.where(Document.status.in_(["routed", "sent"]))
    if status:
        stmt = stmt.where(Document.status == status)
    if urgency:
        stmt = stmt.where(Document.urgency == urgency)
    if doc_type:
        stmt = stmt.where(Document.doc_type == doc_type)
    if sender_contains:
        stmt = stmt.where(Document.sender.ilike(f"%{sender_contains}%"))
    if q:
        like = f"%{q}%"
        stmt = stmt.where(or_(Document.title.ilike(like), Document.sender.ilike(like), Document.text.ilike(like),
                              Document.intake_number.ilike(like)))
    docs = list(db.scalars(stmt))
    out = [serialize_document(d, db) for d in docs]
    if department:
        def dept_of(o):
            if o["assignment"]:
                return o["assignment"]["department"]["name"]
            return o["decision"]["department"]["name"] if o["decision"] and o["decision"]["department"] else None
        out = [o for o in out if dept_of(o) == department][:limit]
    return out


@router.get("/{doc_id}", dependencies=staff)
def get_document(doc_id: int, db: Session = Depends(get_db)):
    return serialize_document(_get(db, doc_id), db, full=True)


@router.get("/{doc_id}/file")
def get_file(doc_id: int, token: str = "", db: Session = Depends(get_db)):
    if (decode_token(token) or {}).get("file") != doc_id:
        raise HTTPException(401, "Faylın linki etibarsızdır və ya vaxtı bitib")
    doc = _get(db, doc_id)
    if not doc.file_path or not Path(doc.file_path).exists():
        raise HTTPException(404, "Fayl yoxdur")
    # inline, so the document page can show PDFs and images in place; the browser still offers to save.
    return FileResponse(doc.file_path, filename=doc.original_filename or Path(doc.file_path).name,
                        content_disposition_type="inline")


class ApproveIn(BaseModel):
    department_id: int
    executor_id: int | None = None
    derkenar_text: str = ""
    user: str = "Kargüzar"


def _approve(db: Session, doc: Document, body: ApproveIn) -> None:
    dept = db.get(Department, body.department_id)
    if not dept:
        raise HTTPException(400, "Şöbə tapılmadı")
    if body.executor_id is not None:
        ex = db.get(Executor, body.executor_id)
        if not ex or ex.department_id != dept.id:
            raise HTTPException(400, "İcraçı bu şöbəyə aid deyil")
    suggested = doc.decision.suggested_department_id if doc.decision else None
    if suggested != dept.id:
        db.add(Correction(document_id=doc.id, from_department_id=suggested, to_department_id=dept.id,
                          document_text=doc.text, user=body.user))
        add_event(db, doc.id, body.user, f"Şöbə dəyişdirildi: {doc.decision.suggested_department.name if suggested else '—'} → {dept.name}")
    if doc.assignment:
        db.delete(doc.assignment)
        db.flush()
    db.add(Assignment(document_id=doc.id, department_id=dept.id, executor_id=body.executor_id,
                      derkenar_text=body.derkenar_text, decided_by="user"))
    doc.status = "sent"
    add_event(db, doc.id, body.user, f"Təsdiqləndi və göndərildi: {dept.name}")


@router.post("/{doc_id}/approve", dependencies=staff)
async def approve(doc_id: int, body: ApproveIn, db: Session = Depends(get_db)):
    doc = _get(db, doc_id)
    _not_processing(doc)
    _approve(db, doc, body)
    db.commit()
    db.refresh(doc)
    data = serialize_document(doc, db, full=True)
    await hub.broadcast({"type": "document_updated", "document": serialize_document(doc, db)})
    return data


class BulkIn(BaseModel):
    ids: list[int]
    user: str = "Kargüzar"


@router.post("/bulk-approve", dependencies=staff)
async def bulk_approve(body: BulkIn, db: Session = Depends(get_db)):
    done = []
    for doc_id in body.ids:
        doc = db.get(Document, doc_id)
        if not doc or doc.status != "pending_review" or not doc.decision or not doc.decision.suggested_department:
            continue
        dept = doc.decision.suggested_department
        ex = dept.executors[0] if dept.executors else None
        _approve(db, doc, ApproveIn(department_id=dept.id, executor_id=ex.id if ex else None,
                                    derkenar_text=doc.decision.derkenar_draft or "", user=body.user))
        done.append(doc.id)
    db.commit()
    for doc_id in done:
        db.refresh(db.get(Document, doc_id))
        await hub.broadcast({"type": "document_updated", "document": serialize_document(db.get(Document, doc_id), db)})
    return {"approved": done}


class ReopenIn(BaseModel):
    user: str = "Kargüzar"


@router.post("/{doc_id}/reopen", dependencies=staff)
async def reopen(doc_id: int, body: ReopenIn, db: Session = Depends(get_db)):
    """Undo a send: back to the review queue. Drops the correction that send created."""
    doc = _get(db, doc_id)
    _not_processing(doc)
    if doc.assignment:
        db.delete(doc.assignment)
    db.execute(delete(Correction).where(Correction.document_id == doc.id))
    doc.status = "pending_review"
    add_event(db, doc.id, body.user, "Göndərmə geri alındı, yenidən yoxlamaya qaytarıldı")
    db.commit()
    db.refresh(doc)
    await hub.broadcast({"type": "document_updated", "document": serialize_document(doc, db)})
    return serialize_document(doc, db, full=True)


@router.post("/{doc_id}/reprocess", dependencies=staff)
async def reprocess(doc_id: int, db: Session = Depends(get_db)):
    doc = _get(db, doc_id)
    if doc.is_sample:
        raise HTTPException(400, "Nümunə sənədlər yenidən emal olunmur")
    _not_processing(doc)
    if doc.assignment:
        db.delete(doc.assignment)
    doc.status, doc.processing_step, doc.error = "processing", "queued", None
    if doc.file_path:
        doc.text = ""
    add_event(db, doc.id, "Sistem", "Yenidən AI emalına göndərildi")
    db.commit()
    db.refresh(doc)
    await hub.broadcast({"type": "document_updated", "document": serialize_document(doc, db)})
    pipeline.enqueue(doc.id)
    return {"ok": True}


class DerkenarIn(BaseModel):
    department_id: int
    executor_id: int | None = None


@router.post("/{doc_id}/derkenar", dependencies=staff)
async def draft_derkenar(doc_id: int, body: DerkenarIn, db: Session = Depends(get_db)):
    doc = _get(db, doc_id)
    dept = db.get(Department, body.department_id)
    if not dept:
        raise HTTPException(400, "Şöbə tapılmadı")
    ex = db.get(Executor, body.executor_id) if body.executor_id else None
    executor = ex.name if ex else dept.head
    deadline = doc.deadline.isoformat() if doc.deadline else None
    try:
        text = await chat(prompts.derkenar_messages(doc.summary or doc.title or "", dept.name, executor, deadline),
                          temperature=0.3, num_predict=200)
    except AIUnavailable:
        text = prompts.derkenar_template(doc.title or "", executor, deadline)
    return {"derkenar_text": text.strip()}


@router.post("/{doc_id}/cancel")
async def cancel(doc_id: int, user: User = Depends(require_user), db: Session = Depends(get_db)):
    doc = _get(db, doc_id)
    if doc.status != "processing":
        raise HTTPException(409, "Sənəd hazırda emal olunmur")
    await pipeline.cancel(doc.id)
    db.expire_all()
    if doc.status != "processing":
        raise HTTPException(409, "Sənəd hazırda emal olunmur")
    doc.status, doc.processing_step, doc.error = "pending_review", "failed", "İşləmə dayandırıldı"
    add_event(db, doc.id, user.name, "AI emalı dayandırıldı")
    db.commit()
    db.refresh(doc)
    await hub.broadcast({"type": "document_updated", "document": serialize_document(doc, db)})
    return serialize_document(doc, db, full=True)


def _stored_files(doc: Document) -> list[Path]:
    if not doc.file_path:
        return []
    upload_dir = settings.upload_dir.resolve()
    path = Path(doc.file_path).resolve()
    if path.parent != upload_dir:
        return []
    return [path, *upload_dir.glob(f"{path.stem}_p*")]


@router.delete("/{doc_id}")
async def discard(doc_id: int, _: User = Depends(require_user), db: Session = Depends(get_db)):
    doc = _get(db, doc_id)
    if doc.status == "processing":
        await pipeline.cancel(doc.id)
        db.expire_all()
    files = _stored_files(doc)
    db.execute(delete(Correction).where(Correction.document_id == doc.id))
    db.delete(doc)
    db.commit()
    for f in files:
        f.unlink(missing_ok=True)
    await hub.broadcast({"type": "document_deleted", "id": doc_id})
    return {"ok": True}
