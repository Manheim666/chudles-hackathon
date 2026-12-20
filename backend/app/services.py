import time
from datetime import date, datetime

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from .models import AppConfig, AuditEvent, Correction, Department, Document

ROUTING_THRESHOLDS = ("classifier_threshold", "llm_threshold")
CONFIG_DEFAULTS: dict = {"classifier_threshold": None, "llm_threshold": None, "auto_routing": True,
                         "always_review": [], "ai_fields": True, "chat_enabled": True}


def add_event(db: Session, doc_id: int, actor: str, text: str) -> None:
    db.add(AuditEvent(document_id=doc_id, actor=actor, text=text))


def next_intake_number(db: Session) -> str:
    last = db.scalar(select(func.max(Document.id))) or 0
    return f"DX-{1001 + last}"


def app_config(db: Session) -> dict:
    saved = {c.key: c.value for c in db.scalars(select(AppConfig).where(AppConfig.key.in_(CONFIG_DEFAULTS)))}
    return {**CONFIG_DEFAULTS, **saved}


def routing_thresholds(config: dict) -> dict[str, float]:
    return {k: config[k] for k in ROUTING_THRESHOLDS if config[k] is not None}


def active_departments(db: Session) -> list[Department]:
    return list(db.scalars(select(Department).where(Department.is_active).order_by(Department.id)))


def parse_date(value) -> date | None:
    if not value or not isinstance(value, str):
        return None
    for fmt in ("%Y-%m-%d", "%d.%m.%Y"):
        try:
            return datetime.strptime(value.strip()[:10], fmt).date()
        except ValueError:
            continue
    return None


def dept_ref(d: Department | None) -> dict | None:
    return {"id": d.id, "name": d.name, "color": d.color} if d else None


FILE_LINK_SECONDS = 3600


def file_url(doc: Document) -> str:
    from .routers.auth import encode_token

    return f"/documents/{doc.id}/file?token={encode_token({'file': doc.id, 'exp': time.time() + FILE_LINK_SECONDS})}"


def serialize_document(doc: Document, db: Session, full: bool = False) -> dict:
    dec = doc.decision
    colors = {d.name: d.color for d in db.scalars(select(Department))} if dec else {}
    decision = None
    if dec:
        scores = sorted(dec.per_department_scores.items(), key=lambda kv: -kv[1])
        decision = {
            "department": dept_ref(dec.suggested_department),
            "confidence": dec.confidence,
            "scores": [{"department": n, "share": s, "color": colors.get(n, "#64748B")} for n, s in scores],
            "votes": dec.votes,
            "source": dec.source,
            "evidence": dec.evidence,
            "derkenar_draft": dec.derkenar_draft,
            "model_name": dec.model_name,
            "latency_ms": dec.latency_ms,
        }
    a = doc.assignment
    assignment = None
    if a:
        assignment = {
            "department": dept_ref(a.department),
            "executor": {"id": a.executor.id, "name": a.executor.name, "title": a.executor.title} if a.executor else None,
            "derkenar_text": a.derkenar_text,
            "decided_by": a.decided_by,
            "decided_at": a.decided_at,
        }
    corrected = db.scalar(select(func.count(Correction.id)).where(Correction.document_id == doc.id)) > 0
    out = {
        "id": doc.id,
        "intake_number": doc.intake_number,
        "source": doc.source,
        "title": doc.title or doc.original_filename or "Adsız sənəd",
        "doc_type": doc.doc_type,
        "sender": doc.sender,
        "outgoing_number": doc.outgoing_number,
        "doc_date": doc.doc_date,
        "deadline": doc.deadline,
        "summary": doc.summary,
        "urgency": doc.urgency,
        "received_at": doc.received_at,
        "status": doc.status,
        "processing_step": doc.processing_step,
        "error": doc.error,
        "is_sample": doc.is_sample,
        "original_filename": doc.original_filename,
        "has_file": bool(doc.file_path),
        "file_url": file_url(doc) if doc.file_path else None,
        "decision": decision,
        "assignment": assignment,
        "corrected": corrected,
    }
    if full:
        out["text"] = doc.text
        out["events"] = [{"time": e.time, "actor": e.actor, "text": e.text} for e in doc.events]
    return out
