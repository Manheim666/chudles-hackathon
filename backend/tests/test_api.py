"""API integration tests over HTTP, on a throwaway SQLite file with the model switched off.

Run from backend/:  .venv/Scripts/python -m tests.test_api
Starts the real app (seed, AI worker, WebSocket hub) with FastAPI's TestClient. Ollama points at a
closed port, so every new document must land in the review queue with an error instead of hanging.
"""
import os
import tempfile
import time
from pathlib import Path

_tmp = tempfile.mkdtemp()
os.environ["DATABASE_URL"] = "sqlite:///" + os.path.join(_tmp, "test.db").replace("\\", "/")
os.environ["OLLAMA_URL"] = "http://127.0.0.1:9"
os.environ["IMAP_HOST"] = ""

from tests import fake_ml  # noqa: E402

os.environ["ML_URL"] = f"http://127.0.0.1:{fake_ml.start()}"
fake_ml.reply["classify"] = {**fake_ml.reply["classify"], "needs_review": True}

from fastapi.testclient import TestClient  # noqa: E402

from app.config import settings  # noqa: E402
from app.db import SessionLocal  # noqa: E402
from app.main import app  # noqa: E402
from app.models import AuditEvent, Correction, Document, RoutingDecision, User  # noqa: E402
from app.routers import chat  # noqa: E402
from app.routers.auth import encode_token  # noqa: E402
from app.routers import documents as documents_router  # noqa: E402
from starlette.websockets import WebSocketDisconnect  # noqa: E402
from sqlalchemy import select  # noqa: E402
from app.routers.documents import MAX_UPLOAD_MB  # noqa: E402

object.__setattr__(settings, "upload_dir", Path(_tmp) / "uploads")
settings.upload_dir.mkdir()


def auth_header(c: TestClient, username: str = "admin", password: str = "admin") -> dict:
    token = c.post("/auth/login", json={"username": username, "password": password}).json()["token"]
    return {"Authorization": f"Bearer {token}"}


def wait_until_processed(client: TestClient, doc_id: int, seconds: float = 15) -> dict:
    end = time.time() + seconds
    while time.time() < end:
        doc = client.get(f"/documents/{doc_id}").json()
        if doc["status"] != "processing" and doc["processing_step"] in ("done", "failed"):
            return doc
        time.sleep(0.2)
    raise AssertionError(f"document {doc_id} still processing after {seconds}s")


def pending_with_decision(client: TestClient) -> dict:
    return next(d for d in client.get("/documents", params={"tab": "review"}).json()
                if d["status"] == "pending_review" and d["decision"])


def department_ids(client: TestClient) -> dict[str, dict]:
    return {d["name"]: d for d in client.get("/departments").json()}


def test_health_reports_model_down(c: TestClient):
    body = c.get("/health").json()
    assert body["api"] is True and body["ollama"] is False and body["model_available"] is False, body
    print("ok  health: API up, model reported down")


def test_login(c: TestClient):
    r = c.post("/auth/login", json={"username": " ADMIN ", "password": "admin"})
    assert r.status_code == 200 and r.json()["role"] == "admin" and r.json()["token"].count(".") == 2
    clerk = c.post("/auth/login", json={"username": "filologiya", "password": "filol123"}).json()
    assert clerk["role"] == "clerk" and clerk["unit"] == "Filologiya fakültəsi" and "password" not in clerk
    for body in [{"username": "admin", "password": "wrong"}, {"username": "nobody", "password": "x"},
                 {"username": "admin", "password": "şifrə"}]:
        assert c.post("/auth/login", json=body).status_code == 401
    assert c.post("/auth/login", json={"username": "admin"}).status_code == 422
    print("ok  login: admin and clerk accepted, wrong or missing password refused")


def test_list_filters(c: TestClient):
    everything = c.get("/documents").json()
    assert everything, "seed should create documents"
    review = c.get("/documents", params={"tab": "review"}).json()
    done = c.get("/documents", params={"tab": "done"}).json()
    assert {d["status"] for d in review} <= {"pending_review", "processing"}
    assert {d["status"] for d in done} <= {"routed", "sent"}
    received = [d["received_at"] for d in everything]
    assert received == sorted(received, reverse=True), "newest first"

    one = everything[0]
    by_number = c.get("/documents", params={"q": one["intake_number"]}).json()
    assert [d["id"] for d in by_number] == [one["id"]]
    assert len(c.get("/documents", params={"limit": 3}).json()) == 3

    dept = next(d for d in everything if d["assignment"])["assignment"]["department"]["name"]
    in_dept = c.get("/documents", params={"department": dept}).json()
    assert in_dept and all((d["assignment"] or d["decision"])["department"]["name"] == dept for d in in_dept)
    assert c.get("/documents", params={"q": "heç-belə-sənəd-yoxdur"}).json() == []
    print(f"ok  list: {len(everything)} documents, tab/search/department/limit filters hold")


def test_get_missing_document(c: TestClient):
    assert c.get("/documents/999999").status_code == 404
    assert c.get(f"/documents/999999/file?token={encode_token({'file': 999999, 'exp': time.time() + 60})}").status_code == 404
    print("ok  missing document: 404 for record and file")


def test_upload_validation(c: TestClient):
    assert c.post("/documents", data={"text": "   "}).status_code == 400
    assert c.post("/documents").status_code == 400
    r = c.post("/documents", files={"file": ("virus.exe", b"MZ", "application/octet-stream")})
    assert r.status_code == 400 and ".exe" in r.json()["detail"]
    print("ok  upload: empty text, nothing and .exe are refused")


def test_text_upload_falls_back_to_review(c: TestClient):
    r = c.post("/documents", data={"text": "Yataqxanada istilik sistemi işləmir.\nTəcili baxın.", "source": "bogus"})
    assert r.status_code == 200
    doc = wait_until_processed(c, r.json()["id"])
    assert doc["status"] == "pending_review" and doc["error"], doc
    assert doc["source"] == "upload", "unknown source falls back to upload"
    assert doc["title"] == "Yataqxanada istilik sistemi işləmir."
    assert any("qəbul" in e["text"] for e in doc["events"])
    print(f"ok  text upload: {doc['intake_number']} goes to review with an error when the model is down")


def test_student_portal_source(c: TestClient):
    r = c.post("/documents", data={"text": "Tələbə müraciəti: Arayış\n\nXahiş edirəm, mənə arayış verilsin.", "source": "lms"})
    doc = wait_until_processed(c, r.json()["id"])
    assert doc["source"] == "lms"
    assert any(e["text"] == "Sənəd qəbul edildi (tələbə portalı)" for e in doc["events"]), doc["events"]
    assert c.post("/documents", data={"text": "a" * 200_001, "source": "lms"}).status_code == 413
    print("ok  student portal: source lms kept, intake event in Azerbaijani, text over 200 000 chars refused")


def test_file_upload_and_download(c: TestClient):
    payload = "Dərs cədvəli haqqında məlumat".encode()
    r = c.post("/documents", files={"file": ("cədvəl.txt", payload, "text/plain")}, data={"source": "scanner"})
    doc = wait_until_processed(c, r.json()["id"])
    assert doc["has_file"] and doc["source"] == "scanner" and doc["original_filename"] == "cədvəl.txt"
    f = c.get(doc["file_url"], headers={"Authorization": ""})
    assert f.status_code == 200 and f.content == payload and f.headers["content-disposition"].startswith("inline")
    print("ok  file upload: stored, downloadable inline, same bytes back")


def test_long_first_line_title_is_cut(c: TestClient):
    words = " ".join(["sözlər"] * 30)
    doc = wait_until_processed(c, c.post("/documents", data={"text": words}).json()["id"])
    assert len(doc["title"]) <= 71 and doc["title"].endswith("…"), doc["title"]
    print("ok  title: long first line is cut at a word with an ellipsis")


def test_approve_validation(c: TestClient):
    doc = pending_with_decision(c)
    depts = department_ids(c)
    a, b = list(depts.values())[:2]
    assert c.post(f"/documents/{doc['id']}/approve", json={"department_id": 999999}).status_code == 400
    wrong_executor = b["executors"][0]["id"]
    r = c.post(f"/documents/{doc['id']}/approve", json={"department_id": a["id"], "executor_id": wrong_executor})
    assert r.status_code == 400
    assert c.post("/documents/999999/approve", json={"department_id": a["id"]}).status_code == 404
    assert c.get(f"/documents/{doc['id']}").json()["status"] == "pending_review", "failed approve changes nothing"
    print("ok  approve: unknown department, foreign executor and missing document are refused")


def test_approve_with_correction_then_reopen(c: TestClient):
    doc = pending_with_decision(c)
    suggested = doc["decision"]["department"]["name"]
    other = next(d for name, d in department_ids(c).items() if name != suggested and d["executors"])
    pairs_before = sum(p["count"] for p in c.get("/stats").json()["corrected_pairs"])

    body = {"department_id": other["id"], "executor_id": other["executors"][0]["id"],
            "derkenar_text": "Baxılsın.", "user": "Test Kargüzar"}
    sent = c.post(f"/documents/{doc['id']}/approve", json=body).json()
    assert sent["status"] == "sent" and sent["corrected"] is True
    assert sent["assignment"]["department"]["id"] == other["id"] and sent["assignment"]["decided_by"] == "user"
    assert sent["assignment"]["derkenar_text"] == "Baxılsın."
    assert any("dəyişdirildi" in e["text"] and e["actor"] == "Test Kargüzar" for e in sent["events"])
    assert sum(p["count"] for p in c.get("/stats").json()["corrected_pairs"]) == pairs_before + 1

    again = c.post(f"/documents/{doc['id']}/approve", json=body).json()
    assert again["assignment"]["department"]["id"] == other["id"], "approving twice keeps one assignment"

    back = c.post(f"/documents/{doc['id']}/reopen", json={"user": "Test Kargüzar"}).json()
    assert back["status"] == "pending_review" and back["assignment"] is None and back["corrected"] is False
    assert sum(p["count"] for p in c.get("/stats").json()["corrected_pairs"]) == pairs_before
    print("ok  approve + reopen: correction counted, assignment replaced, reopen undoes both")


def test_approve_suggested_department_is_not_a_correction(c: TestClient):
    doc = pending_with_decision(c)
    dept_id = doc["decision"]["department"]["id"]
    sent = c.post(f"/documents/{doc['id']}/approve", json={"department_id": dept_id}).json()
    assert sent["status"] == "sent" and sent["corrected"] is False and sent["assignment"]["executor"] is None
    c.post(f"/documents/{doc['id']}/reopen", json={})
    print("ok  approve as suggested: no correction recorded")


def test_bulk_approve_skips_ineligible(c: TestClient):
    review = [d for d in c.get("/documents", params={"tab": "review"}).json()]
    eligible = [d["id"] for d in review if d["status"] == "pending_review" and d["decision"]]
    not_eligible = [d["id"] for d in c.get("/documents", params={"tab": "done"}).json()][:2] + [999999]
    no_decision = [d["id"] for d in review if not d["decision"]]
    target = eligible[:2]
    out = c.post("/documents/bulk-approve", json={"ids": target + not_eligible + no_decision}).json()
    assert out["approved"] == target, out
    for doc_id in target:
        d = c.get(f"/documents/{doc_id}").json()
        assert d["status"] == "sent" and d["assignment"]["department"]["id"] == d["decision"]["department"]["id"]
        c.post(f"/documents/{doc_id}/reopen", json={})
    print(f"ok  bulk approve: {len(target)} approved, {len(not_eligible) + len(no_decision)} skipped")


def test_reprocess_and_derkenar(c: TestClient):
    sample = next(d for d in c.get("/documents").json() if d["is_sample"])
    assert c.post(f"/documents/{sample['id']}/reprocess").status_code == 400
    own = next(d for d in c.get("/documents").json() if not d["is_sample"])
    assert c.post(f"/documents/{own['id']}/reprocess").json() == {"ok": True}
    assert wait_until_processed(c, own["id"])["status"] == "pending_review"

    dept = next(iter(department_ids(c).values()))
    r = c.post(f"/documents/{own['id']}/derkenar", json={"department_id": dept["id"]})
    assert r.status_code == 200 and "icrasını təmin edin" in r.json()["derkenar_text"], r.json()
    assert c.post(f"/documents/{own['id']}/derkenar", json={"department_id": 999999}).status_code == 400
    r = c.post("/documents", files={"file": ("yenidən.txt", "Faylın əsl mətni".encode(), "text/plain")})
    file_doc = wait_until_processed(c, r.json()["id"])
    with SessionLocal() as db:
        db.get(Document, file_doc["id"]).text = "köhnə OCR səs-küyü"
        db.commit()
    assert c.post(f"/documents/{file_doc['id']}/reprocess").json() == {"ok": True}
    assert wait_until_processed(c, file_doc["id"])["text"] == "Faylın əsl mətni"
    print("ok  reprocess: samples refused, own documents rerun, files read again; dərkənar falls back to a template when the model is down")


def test_departments_and_settings_need_admin(c: TestClient):
    clerk = auth_header(c, "umumi", "umumi123")
    body = {"name": "Kənar şöbə", "head": "X"}
    assert c.post("/departments", json=body, headers={"Authorization": ""}).status_code == 401
    assert c.post("/departments", json=body, headers=clerk).status_code == 403
    dept_id = c.get("/departments").json()[0]["id"]
    assert c.patch(f"/departments/{dept_id}", json={"head": "x"}, headers={"Authorization": ""}).status_code == 401
    assert c.patch(f"/departments/{dept_id}", json={"head": "x"}, headers=clerk).status_code == 403
    assert c.get("/settings", headers={"Authorization": ""}).status_code == 401
    assert c.get("/settings", headers=clerk).status_code == 403
    assert c.put("/settings", json={"llm_threshold": 0.5}, headers=clerk).status_code == 403
    print("ok  departments + settings: create, edit and settings refused without an admin token")


def test_departments_and_settings(c: TestClient):
    admin = auth_header(c)
    c.headers.update(admin)
    try:
        _departments_and_settings(c)
    finally:
        c.headers["Authorization"] = f"Bearer {TOKEN[0]}"


def _departments_and_settings(c: TestClient):
    r = c.post("/departments", json={"name": "Test şöbəsi", "head": "Test Müdir", "keywords": "test"})
    assert r.status_code == 200
    created = r.json()
    assert created["executors"] == [{"id": created["executors"][0]["id"], "name": "Test Müdir", "title": "şöbə müdiri"}]
    assert c.post("/departments", json={"name": "Test şöbəsi"}).status_code == 400
    assert c.post("/departments", json={"name": "X"}).status_code == 422

    patched = c.patch(f"/departments/{created['id']}", json={"is_active": False, "color": "#000000"}).json()
    assert patched["is_active"] is False and patched["color"] == "#000000" and patched["name"] == "Test şöbəsi"
    assert c.patch("/departments/999999", json={"head": "x"}).status_code == 404

    with SessionLocal() as db:
        db.add(User(username="testclerk", name="Test", role="clerk", unit="Test şöbəsi", password_hash="x"))
        db.commit()
    c.patch(f"/departments/{created['id']}", json={"name": "Test şöbəsi 2"})
    with SessionLocal() as db:
        assert db.scalar(select(User.unit).where(User.username == "testclerk")) == "Test şöbəsi 2", "rename keeps clerks in their unit"

    assert c.patch(f"/departments/{created['id']}", json={"code": "HACK"}).json()["code"] is None
    start = c.get("/settings").json()
    assert set(start) == {"model_name", "classifier_threshold", "llm_threshold", "auto_routing", "always_review",
                          "ai_fields", "chat_enabled", "defaults"}, start
    assert (start["auto_routing"], start["always_review"], start["ai_fields"], start["chat_enabled"]) == (True, [], True, True)
    assert start["classifier_threshold"] is None and start["llm_threshold"] is None, start
    saved = c.put("/settings", json={"classifier_threshold": 0.7, "llm_threshold": 0.95}).json()
    assert (saved["classifier_threshold"], saved["llm_threshold"]) == (0.7, 0.95), saved
    assert c.put("/settings", json={"classifier_threshold": 1.2}).status_code == 422
    assert c.put("/settings", json={"llm_threshold": 0.4}).status_code == 422
    reset = c.put("/settings", json={"classifier_threshold": None, "llm_threshold": 0.9}).json()
    assert (reset["classifier_threshold"], reset["llm_threshold"]) == (None, 0.9), reset
    flags = c.put("/settings", json={"auto_routing": False, "always_review": ["MALIYYE", "ELM", "ELM"], "ai_fields": False}).json()
    assert (flags["auto_routing"], flags["always_review"], flags["ai_fields"], flags["llm_threshold"]) == (False, ["ELM", "MALIYYE"], False, 0.9), flags
    assert c.put("/settings", json={"always_review": ["YOXDUR"]}).status_code == 422
    c.put("/settings", json={"auto_routing": True, "always_review": [], "ai_fields": True, "llm_threshold": None})
    after = c.get("/settings").json()
    assert (after["auto_routing"], after["always_review"], after["ai_fields"], after["llm_threshold"]) == (True, [], True, None), after
    print("ok  departments + settings: create, duplicate, patch, code read-only, thresholds saved, checked and reset")


def test_stats_and_log(c: TestClient):
    s = c.get("/stats", params={"period": "30d"}).json()
    for key in ["today", "yesterday", "overdue", "pending", "period_total", "by_day", "corrected_pairs", "near_deadline"]:
        assert key in s, key
    assert s["pending"] == len([d for d in c.get("/documents", params={"tab": "review"}).json()])
    deadlines = [d["deadline"] for d in s["near_deadline"]]
    assert deadlines == sorted(deadlines) and len(deadlines) <= 6
    assert all(d["status"] in ("pending_review", "processing") for d in s["near_deadline"]), "only open documents"
    assert c.get("/stats", params={"period": "7d"}).json()["period_total"] <= s["period_total"]

    log = c.get("/admin/log", params={"limit": 5}).json()
    assert len(log) == 5 and [e["id"] for e in log] == sorted((e["id"] for e in log), reverse=True)
    assert len(c.get("/admin/log", params={"limit": 0}).json()) == 1
    print("ok  stats + log: keys present, pending matches the queue, near-deadline sorted, log newest first")


def test_search_parse_without_model(c: TestClient):
    out = c.post("/search/parse", json={"query": "maliyyə sənədləri"}).json()
    assert out["ai"] is False and out["filter"]["text"] == "maliyyə sənədləri", out
    assert c.post("/search/parse", json={"query": ""}).status_code == 422
    print("ok  search parse: plain text search when the model is down")


def test_fetch_email_not_configured(c: TestClient):
    r = c.post("/documents/fetch-email")
    assert r.status_code == 400 and "IMAP" in r.json()["detail"]
    print("ok  fetch e-mail: clear 400 when IMAP is not set up")


def test_mail_is_checked_without_the_button(c: TestClient):
    from email.message import EmailMessage

    from app import mail
    from app.main import check_mail_once

    letter = EmailMessage()
    letter["Subject"] = "Avtomatik poçt yoxlaması"
    letter["From"] = "Leyla <leyla@example.com>"
    letter.set_content("Hörmətli dekan, yataqxanada yer istəyirəm.")
    inbox = [(b"7", letter.as_bytes())]
    seen = []
    saved = mail.configured, mail.fetch_unseen, mail.mark_seen
    mail.configured, mail.fetch_unseen = (lambda: True), (lambda: list(inbox))
    mail.mark_seen = lambda uids: (seen.extend(uids), inbox.clear())
    try:
        c.portal.call(check_mail_once)
        c.portal.call(check_mail_once)
    finally:
        mail.configured, mail.fetch_unseen, mail.mark_seen = saved
    with SessionLocal() as db:
        docs = db.scalars(select(Document).where(Document.title == "Avtomatik poçt yoxlaması")).all()
    assert len(docs) == 1 and docs[0].source == "email", docs
    assert seen == [b"7"], seen
    print("ok  mail: checked in the background, each message imported once")


def test_websocket_announces_upload(c: TestClient):
    with c.websocket_connect(f"/ws?token={TOKEN[0]}") as ws:
        doc_id = c.post("/documents", data={"text": "Canlı yenilənmə yoxlaması"}).json()["id"]
        seen = []
        for _ in range(20):
            msg = ws.receive_json()
            seen.append(msg["type"])
            if msg["type"] == "document_received":
                assert msg["document"]["id"] == doc_id
                break
        else:
            raise AssertionError(f"no document_received, got {seen}")
    wait_until_processed(c, doc_id)
    print("ok  websocket: new upload is announced to connected clients")


def test_unreadable_file_goes_to_review(c: TestClient):
    r = c.post("/documents", files={"file": ("pozuq.pdf", b"%PDF-1.4 not really a pdf", "application/pdf")})
    doc = wait_until_processed(c, r.json()["id"])
    assert doc["status"] == "pending_review" and doc["processing_step"] == "failed" and doc["error"], doc
    print("ok  broken PDF: goes to review with an error instead of hanging in processing")


def test_oversized_upload_refused(c: TestClient):
    big = b"x" * (MAX_UPLOAD_MB * 1024 * 1024 + 1)
    r = c.post("/documents", files={"file": ("böyük.txt", big, "text/plain")})
    assert r.status_code == 413, r.status_code
    assert MAX_UPLOAD_MB == 10 and r.json()["detail"] == "Fayl 10 MB-dan böyük ola bilməz."
    print(f"ok  upload: files over {MAX_UPLOAD_MB} MB are refused with 413")


def test_cancel_document(c: TestClient):
    user = auth_header(c, "umumi", "umumi123")
    with SessionLocal() as db:
        doc = Document(intake_number=f"T-C{time.time_ns()}", text="x", status="processing", processing_step="queued")
        db.add(doc)
        db.commit()
        doc_id = doc.id
    assert c.post(f"/documents/{doc_id}/cancel", headers={"Authorization": ""}).status_code == 401
    r = c.post(f"/documents/{doc_id}/cancel", headers=user)
    assert r.status_code == 200, r.text
    out = r.json()
    assert out["status"] == "pending_review" and out["processing_step"] == "failed" and out["error"] == "İşləmə dayandırıldı", out
    assert any(e["text"] == "AI emalı dayandırıldı" for e in out["events"]), out["events"]
    assert c.post(f"/documents/{doc_id}/cancel", headers=user).status_code == 409
    assert c.post("/documents/999999/cancel", headers=user).status_code == 404
    print("ok  cancel: processing document goes to review as stopped, 409 when not processing, needs login")


def test_delete_document(c: TestClient):
    user = auth_header(c, "umumi", "umumi123")
    r = c.post("/documents", files={"file": ("silinəcək.txt", "Silinəcək sənəd mətni".encode(), "text/plain")})
    doc = wait_until_processed(c, r.json()["id"])
    with SessionLocal() as db:
        stored = Path(db.get(Document, doc["id"]).file_path)
        db.add(Correction(document_id=doc["id"], to_department_id=department_ids(c)["Ümumi şöbə"]["id"], user="t"))
        db.commit()
    page_image = stored.with_name(f"{stored.stem}_p1.jpg")
    page_image.write_bytes(b"jpg")
    assert stored.exists()
    assert c.delete(f"/documents/{doc['id']}", headers={"Authorization": ""}).status_code == 401
    assert c.delete(f"/documents/{doc['id']}", headers=user).status_code == 200
    assert c.get(f"/documents/{doc['id']}").status_code == 404
    assert not stored.exists() and not page_image.exists()
    with SessionLocal() as db:
        for model in (Correction, AuditEvent, RoutingDecision):
            assert not db.scalars(select(model).where(model.document_id == doc["id"])).first(), model
    assert c.delete(f"/documents/{doc['id']}", headers=user).status_code == 404

    asset = Path(__file__).parent.parent / "app" / "seed_assets" / "skan_yataqxana.jpg"
    with SessionLocal() as db:
        outside = Document(intake_number=f"T-D{time.time_ns()}", text="x", status="pending_review", file_path=str(asset))
        db.add(outside)
        db.commit()
        outside_id = outside.id
    assert c.delete(f"/documents/{outside_id}", headers=user).status_code == 200
    assert asset.exists(), "files outside the upload folder are never deleted"
    print("ok  delete: document, its rows, upload and page images removed; seed assets kept; needs login")


def test_reprocess_sent_document_drops_old_assignment(c: TestClient):
    own = next(d for d in c.get("/documents").json() if not d["is_sample"] and d["status"] == "pending_review")
    dept = next(iter(department_ids(c).values()))
    assert c.post(f"/documents/{own['id']}/approve", json={"department_id": dept["id"]}).json()["status"] == "sent"
    assert c.post(f"/documents/{own['id']}/reprocess").status_code == 200
    doc = wait_until_processed(c, own["id"])
    assert doc["status"] == "pending_review" and doc["assignment"] is None, doc
    print("ok  reprocess after send: old assignment is dropped")


def test_no_decisions_while_processing(c: TestClient):
    doc_id = next(d["id"] for d in c.get("/documents").json() if not d["is_sample"] and d["status"] == "pending_review")
    with SessionLocal() as db:
        db.get(Document, doc_id).status = "processing"
        db.commit()
    dept = next(iter(department_ids(c).values()))
    assert c.post(f"/documents/{doc_id}/approve", json={"department_id": dept["id"]}).status_code == 409
    assert c.post(f"/documents/{doc_id}/reprocess").status_code == 409
    assert c.post(f"/documents/{doc_id}/reopen", json={}).status_code == 409
    with SessionLocal() as db:
        db.get(Document, doc_id).status = "pending_review"
        db.commit()
    print("ok  approve, reprocess and reopen are refused while the AI is still working")


def test_department_filter_applies_before_limit(c: TestClient):
    everything = c.get("/documents").json()
    oldest = next(d for d in reversed(everything) if d["assignment"] or d["decision"])
    dept = (oldest["assignment"] or oldest["decision"])["department"]["name"]
    newest_dept = (everything[0]["assignment"] or everything[0]["decision"] or {"department": {"name": None}})["department"]["name"]
    out = c.get("/documents", params={"department": dept, "limit": 1}).json()
    assert len(out) == 1 and (dept != newest_dept or out[0]["id"] == everything[0]["id"]), (dept, out)
    assert len(c.get("/documents", params={"limit": -1}).json()) <= 500
    print("ok  department filter: limit counts matching documents, negative limit is capped")


def test_bulk_approve_broadcast_has_assignment(c: TestClient):
    doc_id = pending_with_decision(c)["id"]
    with c.websocket_connect(f"/ws?token={TOKEN[0]}") as ws:
        c.post("/documents/bulk-approve", json={"ids": [doc_id]})
        for _ in range(20):
            msg = ws.receive_json()
            if msg["type"] == "document_updated" and msg["document"]["id"] == doc_id:
                assert msg["document"]["status"] == "sent" and msg["document"]["assignment"], msg["document"]
                break
        else:
            raise AssertionError("no document_updated for the bulk-approved document")
    c.post(f"/documents/{doc_id}/reopen", json={})
    print("ok  bulk approve: live update carries the new assignment")


def test_chat(c: TestClient):
    chat.QUESTIONS_PER_MINUTE = 1000
    question = {"question": "Mühazirə dərsi neçə bal ilə qiymətləndirilir?"}
    r = c.post("/chat", json=question)
    assert r.status_code == 200 and r.json() == fake_ml.reply["chat"], r.text
    assert c.post("/chat", json=question, headers={"Origin": "http://localhost:3000"}).headers["access-control-allow-origin"] == "http://localhost:3000"

    not_found = {"answer": "Bu sual üzrə rəsmi sənədlərdə məlumat tapmadım.", "found": False, "sources": [], "model": "fake"}
    fake_ml.reply["chat"], answer = not_found, fake_ml.reply["chat"]
    assert c.post("/chat", json=question).json() == not_found
    fake_ml.reply["chat"] = answer

    assert c.get("/chat/status").json() == {"enabled": True}
    c.put("/settings", json={"chat_enabled": False}, headers=auth_header(c))
    r = c.post("/chat", json=question)
    assert r.status_code == 503 and r.json()["detail"] == "Çatbot hazırda söndürülüb.", r.text
    assert c.get("/chat/status", headers={"Authorization": ""}).json() == {"enabled": False}
    c.put("/settings", json={"chat_enabled": True}, headers=auth_header(c))
    assert c.post("/chat", json=question).status_code == 200

    for bad in [{"question": ""}, {"question": "   "}, {"question": "a" * 1001}, {}]:
        assert c.post("/chat", json=bad).status_code == 422, bad
    assert c.post("/chat", json={"question": "a" * 1000}).status_code == 200

    fake_ml.reply["status"] = 500
    r = c.post("/chat", json=question)
    fake_ml.reply["status"] = 200
    assert r.status_code == 503 and r.json()["detail"] == "Çatbot hazırda əlçatan deyil. Bir az sonra yenidən yoxlayın."

    preparing = "Çatbot sənədləri hazırlayır. Bir neçə dəqiqə sonra yenidən yoxlayın."
    fake_ml.reply["status"], fake_ml.reply["chat"] = 503, {"detail": preparing}
    r = c.post("/chat", json=question)
    fake_ml.reply["status"], fake_ml.reply["chat"] = 200, answer
    assert r.status_code == 503 and r.json()["detail"] == preparing, r.text

    chat.QUESTIONS_PER_MINUTE = 20
    chat._asked_at.clear()
    codes = [c.post("/chat", json=question).status_code for _ in range(21)]
    assert codes == [200] * 20 + [429], codes
    assert c.post("/chat", json=question).json()["detail"] == "Çox sual göndərdiniz. Bir dəqiqə sonra yenidən yoxlayın."
    chat._asked_at.clear()
    print("ok  chat: answer, not found, 422 for empty/too long, 503 when ML fails, CORS, 429 after 20 a minute")


TOKEN = [""]


def test_staff_endpoints_need_login(c: TestClient):
    anonymous = {"Authorization": ""}
    for method, path in [("get", "/documents"), ("get", "/documents/1"), ("post", "/documents/1/approve"),
                         ("post", "/documents/bulk-approve"), ("post", "/documents/1/reopen"), ("post", "/documents/1/reprocess"),
                         ("post", "/documents/1/derkenar"), ("post", "/documents/fetch-email"), ("get", "/departments"),
                         ("get", "/stats"), ("get", "/admin/log"), ("post", "/search/parse"), ("get", "/admin/users")]:
        assert getattr(c, method)(path, headers=anonymous).status_code == 401, (method, path)
    doc = c.get("/documents").json()[0]
    assert c.get(f"/documents/{doc['id']}/file", headers=anonymous).status_code == 401
    assert c.get(f"/documents/{doc['id']}/file?token={TOKEN[0]}", headers=anonymous).status_code == 401, "a login token is not a file link"
    other = encode_token({"file": doc["id"] + 1, "exp": time.time() + 60})
    assert c.get(f"/documents/{doc['id']}/file?token={other}", headers=anonymous).status_code == 401
    try:
        with c.websocket_connect("/ws") as ws:
            ws.receive_json()
        raise AssertionError("websocket without a token must be refused")
    except WebSocketDisconnect:
        pass
    assert c.get("/health", headers=anonymous).status_code == 200
    print("ok  staff endpoints, files and the live feed need a login; health stays public")


def test_public_intake_is_rate_limited(c: TestClient):
    anonymous = {"Authorization": ""}
    documents_router._uploaded_at.clear()
    codes = [c.post("/documents", data={"text": f"Tələbə müraciəti {i}", "source": "lms"}, headers=anonymous).status_code
             for i in range(documents_router.PUBLIC_UPLOADS_PER_MINUTE + 1)]
    assert codes[:-1] == [200] * documents_router.PUBLIC_UPLOADS_PER_MINUTE and codes[-1] == 429, codes
    assert c.post("/documents", data={"text": "Kargüzarın sənədi"}).status_code == 200, "signed-in staff are not limited"
    documents_router._uploaded_at.clear()
    for origin, allowed in [("http://localhost:3300", True), ("http://127.0.0.1:3000", True), ("https://evil.example", False)]:
        r = c.options("/documents", headers={"Origin": origin, "Access-Control-Request-Method": "POST"})
        assert (r.status_code == 200) is allowed, (origin, r.status_code)
    print(f"ok  public intake: {documents_router.PUBLIC_UPLOADS_PER_MINUTE} a minute per address, then 429; staff not limited; "
          "any localhost port passes CORS")


def test_cors_allows_local_frontend_on_any_port(c: TestClient):
    preflight = {"Access-Control-Request-Method": "POST", "Access-Control-Request-Headers": "authorization"}
    for origin in ("http://localhost:3300", "http://127.0.0.1:3000"):
        r = c.options("/documents", headers={"Origin": origin, **preflight})
        assert r.status_code == 200 and r.headers["access-control-allow-origin"] == origin
    assert c.options("/documents", headers={"Origin": "http://evil.example", **preflight}).status_code == 400
    print("ok  cors: local frontend on any port, other sites refused")


def main():
    with TestClient(app) as c:
        TOKEN[0] = c.post("/auth/login", json={"username": "admin", "password": "admin"}).json()["token"]
        c.headers["Authorization"] = f"Bearer {TOKEN[0]}"
        for name, fn in list(globals().items()):
            if name.startswith("test_") and callable(fn):
                fn(c)
    print("test_api: ok")


if __name__ == "__main__":
    main()
