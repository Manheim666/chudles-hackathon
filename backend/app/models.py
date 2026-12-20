from datetime import date, datetime

from sqlalchemy import JSON, Boolean, Date, DateTime, Float, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .db import Base


def now() -> datetime:
    return datetime.now()


class Department(Base):
    __tablename__ = "departments"
    id: Mapped[int] = mapped_column(primary_key=True)
    code: Mapped[str | None] = mapped_column(String(40), unique=True)
    name: Mapped[str] = mapped_column(String(120), unique=True)
    description: Mapped[str] = mapped_column(Text, default="")  # goes into the prompt
    keywords: Mapped[str] = mapped_column(Text, default="")  # comma separated
    head: Mapped[str] = mapped_column(String(120), default="")
    color: Mapped[str] = mapped_column(String(9), default="#64748B")
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    executors: Mapped[list["Executor"]] = relationship(back_populates="department", order_by="Executor.id")


class Executor(Base):
    __tablename__ = "executors"
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(120))
    title: Mapped[str] = mapped_column(String(120), default="")
    department_id: Mapped[int] = mapped_column(ForeignKey("departments.id"))
    department: Mapped[Department] = relationship(back_populates="executors")


class Document(Base):
    __tablename__ = "documents"
    id: Mapped[int] = mapped_column(primary_key=True)
    intake_number: Mapped[str] = mapped_column(String(40), unique=True)
    source: Mapped[str] = mapped_column(String(20), default="upload")  # email|scanner|eds|upload|phone|lms
    file_path: Mapped[str | None] = mapped_column(String(500))
    original_filename: Mapped[str | None] = mapped_column(String(300))
    text: Mapped[str] = mapped_column(Text, default="")
    title: Mapped[str | None] = mapped_column(String(300))
    doc_type: Mapped[str | None] = mapped_column(String(40))
    sender: Mapped[str | None] = mapped_column(String(300))
    outgoing_number: Mapped[str | None] = mapped_column(String(80))
    doc_date: Mapped[date | None] = mapped_column(Date)
    deadline: Mapped[date | None] = mapped_column(Date)
    summary: Mapped[str | None] = mapped_column(Text)
    urgency: Mapped[str | None] = mapped_column(String(20))  # Təcili|Orta|Adi
    received_at: Mapped[datetime] = mapped_column(DateTime, default=now)
    # processing -> pending_review | routed -> sent
    status: Mapped[str] = mapped_column(String(20), default="processing")
    processing_step: Mapped[str | None] = mapped_column(String(20))  # ocr|extract|classify|derkenar|done|failed
    error: Mapped[str | None] = mapped_column(Text)
    is_sample: Mapped[bool] = mapped_column(Boolean, default=False)

    decisions: Mapped[list["RoutingDecision"]] = relationship(order_by="RoutingDecision.id", cascade="all, delete-orphan")
    assignment: Mapped["Assignment | None"] = relationship(uselist=False, cascade="all, delete-orphan")
    events: Mapped[list["AuditEvent"]] = relationship(order_by="AuditEvent.id", cascade="all, delete-orphan")

    @property
    def decision(self) -> "RoutingDecision | None":
        return self.decisions[-1] if self.decisions else None


class RoutingDecision(Base):
    __tablename__ = "routing_decisions"
    id: Mapped[int] = mapped_column(primary_key=True)
    document_id: Mapped[int] = mapped_column(ForeignKey("documents.id"))
    suggested_department_id: Mapped[int | None] = mapped_column(ForeignKey("departments.id"))
    confidence: Mapped[float] = mapped_column(Float, default=0.0)
    per_department_scores: Mapped[dict] = mapped_column(JSON, default=dict)
    votes: Mapped[list] = mapped_column(JSON, default=list)
    source: Mapped[str | None] = mapped_column(String(20))
    evidence: Mapped[list] = mapped_column(JSON, default=list)
    derkenar_draft: Mapped[str | None] = mapped_column(Text)
    model_name: Mapped[str] = mapped_column(String(120))
    latency_ms: Mapped[int] = mapped_column(Integer, default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=now)
    suggested_department: Mapped[Department | None] = relationship()


class Assignment(Base):
    __tablename__ = "assignments"
    id: Mapped[int] = mapped_column(primary_key=True)
    document_id: Mapped[int] = mapped_column(ForeignKey("documents.id"), unique=True)
    department_id: Mapped[int] = mapped_column(ForeignKey("departments.id"))
    executor_id: Mapped[int | None] = mapped_column(ForeignKey("executors.id"))
    derkenar_text: Mapped[str] = mapped_column(Text, default="")
    decided_by: Mapped[str] = mapped_column(String(10))  # ai|user
    decided_at: Mapped[datetime] = mapped_column(DateTime, default=now)
    department: Mapped[Department] = relationship()
    executor: Mapped[Executor | None] = relationship()


class Correction(Base):
    __tablename__ = "corrections"
    id: Mapped[int] = mapped_column(primary_key=True)
    document_id: Mapped[int] = mapped_column(ForeignKey("documents.id"))
    from_department_id: Mapped[int | None] = mapped_column(ForeignKey("departments.id"))
    to_department_id: Mapped[int] = mapped_column(ForeignKey("departments.id"))
    document_text: Mapped[str] = mapped_column(Text, default="")  # kept for the next fine-tune
    user: Mapped[str] = mapped_column(String(120))
    created_at: Mapped[datetime] = mapped_column(DateTime, default=now)


class AuditEvent(Base):
    __tablename__ = "audit_events"
    id: Mapped[int] = mapped_column(primary_key=True)
    document_id: Mapped[int] = mapped_column(ForeignKey("documents.id"))
    time: Mapped[datetime] = mapped_column(DateTime, default=now)
    actor: Mapped[str] = mapped_column(String(120))
    text: Mapped[str] = mapped_column(Text)



class AppConfig(Base):
    __tablename__ = "app_config"
    key: Mapped[str] = mapped_column(String(40), primary_key=True)
    value: Mapped[object] = mapped_column(JSON)


class User(Base):
    __tablename__ = "users"
    id: Mapped[int] = mapped_column(primary_key=True)
    username: Mapped[str] = mapped_column(String(60), unique=True)
    name: Mapped[str] = mapped_column(String(120))
    role: Mapped[str] = mapped_column(String(10))  # admin|clerk
    unit: Mapped[str] = mapped_column(String(120), default="")
    password_hash: Mapped[str] = mapped_column(String(200))
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
