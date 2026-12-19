from collections import Counter
from datetime import date, datetime, timedelta

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from ..ai import prompts
from ..ai.ollama_client import AIUnavailable, chat_json, health
from ..config import settings
from ..db import get_db
from ..models import Assignment, AuditEvent, Correction, Department, Document, Executor, User
from ..services import active_departments, get_threshold, serialize_document, set_threshold

router = APIRouter(tags=["admin"])


def _dept_out(d: Department, month_count: int = 0) -> dict:
    return {
        "id": d.id, "name": d.name, "description": d.description, "keywords": d.keywords, "head": d.head,
        "color": d.color, "is_active": d.is_active, "month_count": month_count,
        "executors": [{"id": e.id, "name": e.name, "title": e.title} for e in d.executors],
    }


@router.get("/departments")
def list_departments(db: Session = Depends(get_db)):
    since = datetime.now() - timedelta(days=30)
    counts = dict(db.execute(
        select(Assignment.department_id, func.count()).where(Assignment.decided_at >= since)
        .group_by(Assignment.department_id)
    ).all())
    return [_dept_out(d, counts.get(d.id, 0)) for d in db.scalars(select(Department).order_by(Department.id))]


class DepartmentIn(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    description: str = ""
    keywords: str = ""
    head: str = ""
    color: str = "#64748B"
    is_active: bool = True
    executors: list[dict] = []


@router.post("/departments")
def create_department(body: DepartmentIn, db: Session = Depends(get_db)):
    if db.scalar(select(Department).where(Department.name == body.name)):
        raise HTTPException(400, "Bu adda şöbə artıq var")
    d = Department(**body.model_dump(exclude={"executors"}))
    d.executors = [Executor(name=e["name"], title=e.get("title", "")) for e in body.executors if e.get("name")]
    if not d.executors and body.head:
        d.executors = [Executor(name=body.head, title="şöbə müdiri")]
    db.add(d)
    db.commit()
    return _dept_out(d)


class ExecutorIn(BaseModel):
    id: int | None = None
    name: str = Field(min_length=2, max_length=120)
    title: str = Field(default="", max_length=120)


class DepartmentPatch(BaseModel):
    name: str | None = Field(default=None, min_length=2, max_length=120)
    executors: list[ExecutorIn] | None = None
    description: str | None = None
    keywords: str | None = None
    head: str | None = None
    color: str | None = None
    is_active: bool | None = None


@router.patch("/departments/{dept_id}")
def update_department(dept_id: int, body: DepartmentPatch, db: Session = Depends(get_db)):
    d = db.get(Department, dept_id)
    if not d:
        raise HTTPException(404, "Şöbə tapılmadı")
    if body.name and body.name != d.name and db.scalar(select(Department.id).where(Department.name == body.name)):
        raise HTTPException(400, "Bu adda şöbə artıq var")
    if body.name and body.name != d.name:
        db.execute(update(User).where(User.unit == d.name).values(unit=body.name))
    for k, v in body.model_dump(exclude_none=True, exclude={"executors"}).items():
        setattr(d, k, v)
    if body.executors is not None:
        _replace_executors(d, body.executors, db)
    db.commit()
    return _dept_out(d)


def _replace_executors(d: Department, wanted: list[ExecutorIn], db: Session) -> None:
    current = {e.id: e for e in d.executors}
    kept = {e.id for e in wanted if e.id in current}
    for gone in (e for i, e in current.items() if i not in kept):
        if db.scalar(select(Assignment.id).where(Assignment.executor_id == gone.id).limit(1)):
            raise HTTPException(400, f"{gone.name} artıq sənədlərə təyin olunub, silmək olmaz")
        d.executors.remove(gone)
        db.delete(gone)
    for e in wanted:
        if e.id in current:
            current[e.id].name, current[e.id].title = e.name.strip(), e.title.strip()
        else:
            d.executors.append(Executor(name=e.name.strip(), title=e.title.strip()))


class SettingsIn(BaseModel):
    auto_route_threshold: int = Field(ge=50, le=100)


@router.get("/settings")
def get_settings(db: Session = Depends(get_db)):
    return {"auto_route_threshold": get_threshold(db), "model_name": settings.model_name,
            "votes_k": settings.votes_k}


@router.put("/settings")
def put_settings(body: SettingsIn, db: Session = Depends(get_db)):
    set_threshold(db, body.auto_route_threshold)
    db.commit()
    return get_settings(db)


@router.get("/health")
async def get_health():
    return {"api": True, **(await health())}


@router.get("/stats")
def stats(period: str = "7d", db: Session = Depends(get_db)):
    days = 30 if period == "30d" else 7
    today = date.today()
    start = datetime.combine(today - timedelta(days=days - 1), datetime.min.time())
    docs = list(db.scalars(select(Document).where(Document.received_at >= start)))
    today_docs = [d for d in docs if d.received_at.date() == today]
    all_docs = list(db.scalars(select(Document)))
    pending = [d for d in all_docs if d.status in ("pending_review", "processing")]

    by_day: dict[str, Counter] = {}
    for d in docs:
        key = d.received_at.date().isoformat()
        by_day.setdefault(key, Counter())["ai" if d.status == "routed" else "human" if d.status == "sent" else "open"] += 1
    reviewed = [d for d in all_docs if d.status == "sent" and d.decision]
    confirmed = [d for d in reviewed if d.assignment and d.assignment.department_id == d.decision.suggested_department_id]

    names = {d.id: d.name for d in db.scalars(select(Department))}
    pairs = Counter(
        (names.get(c.from_department_id, "—"), names.get(c.to_department_id, "—"))
        for c in db.scalars(select(Correction))
    )
    latencies = [d.decision.latency_ms for d in all_docs if d.decision and d.decision.latency_ms]
    near = sorted((d for d in all_docs if d.deadline and d.status in ("pending_review", "processing") and d.deadline <= today + timedelta(days=3)),
                  key=lambda d: d.deadline)
    return {
        "today": len(today_docs),
        "yesterday": sum(1 for d in all_docs if d.received_at.date() == today - timedelta(days=1)),
        "overdue": sum(1 for d in all_docs if d.deadline and d.deadline < today and d.status in ("pending_review", "processing")),
        "auto_routed_today": sum(1 for d in today_docs if d.status == "routed"),
        "pending": len(pending),
        "urgent_pending": sum(1 for d in pending if d.urgency == "Təcili"),
        "period_total": len(docs),
        "auto_share": (sum(1 for d in docs if d.status == "routed") / len(docs)) if docs else None,
        "human_accuracy": (len(confirmed) / len(reviewed)) if reviewed else None,
        "avg_latency_ms": (sum(latencies) / len(latencies)) if latencies else None,
        "by_day": [{"date": k, **v} for k, v in sorted(by_day.items())],
        "corrected_pairs": [{"from": a, "to": b, "count": n} for (a, b), n in pairs.most_common(5)],
        "near_deadline": [serialize_document(d, db) for d in near[:6]],
    }


@router.get("/admin/log")
def audit_log(limit: int = 100, db: Session = Depends(get_db)):
    """Newest audit events across all documents, for the admin page."""
    rows = db.execute(
        select(AuditEvent, Document.intake_number, Document.title).join(Document, AuditEvent.document_id == Document.id)
        .order_by(AuditEvent.id.desc()).limit(min(max(limit, 1), 500))
    ).all()
    return [{"id": e.id, "document_id": e.document_id, "intake_number": n, "title": t, "time": e.time,
             "actor": e.actor, "text": e.text} for e, n, t in rows]


class SearchIn(BaseModel):
    query: str = Field(min_length=1, max_length=300)


STATUS_LABEL = {"pending_review": "Yoxlama gözləyir", "routed": "Avtomatik göndərilib", "sent": "Təsdiqlənib"}


@router.post("/search/parse")
async def parse_search(body: SearchIn, db: Session = Depends(get_db)):
    """Natural-language query -> filter object, via a schema-constrained LLM call."""
    names = [d.name for d in active_departments(db)]
    try:
        f = await chat_json(
            [{"role": "system", "content": prompts.SEARCH_SYSTEM + "\nŞöbələr: " + ", ".join(names)},
             {"role": "user", "content": body.query}],
            prompts.search_schema(names), temperature=0, num_predict=150,
        )
        ai = True
    except AIUnavailable:
        f = {"text": body.query}
        ai = False
    filt = {k: f.get(k) for k in ("department", "urgency", "status", "doc_type", "sender_contains", "text")}
    chips = []
    if filt["department"]:
        chips.append(f"Şöbə: {filt['department']}")
    if filt["urgency"]:
        chips.append(filt["urgency"])
    if filt["status"]:
        chips.append(STATUS_LABEL.get(filt["status"], filt["status"]))
    if filt["doc_type"]:
        chips.append(f"Növ: {filt['doc_type']}")
    if filt["sender_contains"]:
        chips.append(f"Göndərən: {filt['sender_contains']}")
    if filt["text"]:
        chips.append(f"Mətn: «{filt['text']}»")
    return {"filter": filt, "chips": chips, "ai": ai}
