"""Database tests on a throwaway SQLite file.

Run from backend/:  .venv/Scripts/python -m tests.test_db
Checks: seed fills departments and executors once, foreign keys are enforced,
intake numbers are unique and keep counting, deleting a document removes its
decisions, assignment and history.
Also: an old database without the new columns is rebuilt at startup.
"""
import os
import tempfile

os.environ["DATABASE_URL"] = "sqlite:///" + os.path.join(tempfile.mkdtemp(), "test.db").replace("\\", "/")

from sqlalchemy import func, select, text  # noqa: E402
from sqlalchemy.exc import IntegrityError  # noqa: E402

from app.config import settings  # noqa: E402
from app.db import SessionLocal, engine  # noqa: E402
from app.models import (  # noqa: E402
    Assignment,
    AuditEvent,
    Department,
    Document,
    Executor,
    RoutingDecision,
)
from app.seed import seed  # noqa: E402
from app.services import add_event, next_intake_number  # noqa: E402


def count(db, model) -> int:
    return db.scalar(select(func.count()).select_from(model))


def test_seed_runs_once():
    seed(reset=True)
    with SessionLocal() as db:
        departments, executors, documents = count(db, Department), count(db, Executor), count(db, Document)
    assert departments > 0 and executors > 0 and documents > 0, (departments, executors, documents)
    seed()
    with SessionLocal() as db:
        assert (count(db, Department), count(db, Executor), count(db, Document)) == (departments, executors, documents)
        orphans = db.scalar(select(func.count()).select_from(Executor).where(Executor.department_id.is_(None)))
        assert orphans == 0
    print(f"ok  seed: {departments} departments, {executors} executors, {documents} documents; second run adds nothing")


def test_foreign_keys_enforced():
    with SessionLocal() as db:
        db.add(RoutingDecision(document_id=999_999, model_name="test"))
        try:
            db.commit()
        except IntegrityError:
            db.rollback()
        else:
            raise AssertionError("decision for a missing document was saved")
    print("ok  foreign keys: decision for a missing document is rejected")


def test_intake_number_unique_and_continues():
    with SessionLocal() as db:
        taken = db.scalar(select(Document.intake_number).limit(1))
        db.add(Document(intake_number=taken))
        try:
            db.commit()
        except IntegrityError:
            db.rollback()
        else:
            raise AssertionError(f"duplicate intake number {taken} was saved")
        number = next_intake_number(db)
        assert db.scalar(select(Document.id).where(Document.intake_number == number)) is None, number
        db.add(Document(intake_number=number))
        db.commit()
        assert next_intake_number(db) != number
    print(f"ok  intake numbers: duplicates rejected, next free one is {number}")


def test_delete_document_cascades():
    with SessionLocal() as db:
        department = db.scalar(select(Department).limit(1))
        doc = Document(intake_number="DX-TEST-CASCADE", text="Test")
        db.add(doc)
        db.flush()
        db.add(RoutingDecision(document_id=doc.id, suggested_department_id=department.id, confidence=0.8, model_name="test"))
        db.add(Assignment(document_id=doc.id, department_id=department.id, decided_by="user"))
        add_event(db, doc.id, "test", "Yaradıldı")
        db.commit()
        doc_id = doc.id

        db.delete(db.get(Document, doc_id))
        db.commit()
        for model in (RoutingDecision, Assignment, AuditEvent):
            left = db.scalar(select(func.count()).select_from(model).where(model.document_id == doc_id))
            assert left == 0, (model.__name__, left)
    print("ok  delete document: decisions, assignment and history go with it")


def test_outdated_schema_rebuilt():
    with engine.begin() as conn:
        conn.execute(text("ALTER TABLE routing_decisions DROP COLUMN source"))
        conn.execute(text("INSERT INTO departments (name, description, keywords, head, color, is_active) VALUES ('Köhnə', '', '', '', '#000000', 1)"))
    seed()
    with SessionLocal() as db:
        codes = set(db.scalars(select(Department.code)))
        assert codes == {"KADRLAR", "TEDRIS", "QEBUL", "UMUMI", "BEYNELXALQ", "ELM", "MALIYYE"}, codes
        assert "Köhnə" not in set(db.scalars(select(Department.name)))
    print("ok  old schema: rebuilt and reseeded from taxonomy.yaml at startup")


if __name__ == "__main__":
    test_seed_runs_once()
    test_foreign_keys_enforced()
    test_intake_number_unique_and_continues()
    test_delete_document_cascades()
    test_outdated_schema_rebuilt()
