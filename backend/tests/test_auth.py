"""Login, JWT, user management and department editing tests on a throwaway SQLite file.

Run from backend/:  .venv/Scripts/python -m tests.test_auth
Checks: seeded users log in with an 8 hour token, wrong passwords and disabled
users are refused, tampered or expired tokens do not decode, user endpoints
need an admin token, the last admin cannot be removed, and department
executors can be renamed, added and removed unless documents use them.
"""
import os
import tempfile
import time

os.environ["DATABASE_URL"] = "sqlite:///" + os.path.join(tempfile.mkdtemp(), "test.db").replace("\\", "/")

from fastapi import FastAPI  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app.config import settings  # noqa: E402
from app.db import SessionLocal  # noqa: E402
from app.models import Assignment, Document  # noqa: E402
from app.routers import admin, auth  # noqa: E402
from app.routers.auth import decode_token, encode_token, hash_password, verify_password  # noqa: E402
from app.seed import seed  # noqa: E402


def make_client() -> TestClient:
    seed()
    db = SessionLocal()
    auth.seed_users(db)
    auth.seed_users(db)
    db.close()
    app = FastAPI()
    app.include_router(auth.router)
    app.include_router(admin.router)
    return TestClient(app)


def login(c: TestClient, username: str, password: str):
    return c.post("/auth/login", json={"username": username, "password": password})


def main():
    c = make_client()

    stored = hash_password("secret")
    assert stored != hash_password("secret") and verify_password("secret", stored) and not verify_password("x", stored)

    before = time.time()
    r = login(c, "  Admin ", "admin")
    assert r.status_code == 200, r.text
    me = r.json()
    assert me["role"] == "admin" and "password_hash" not in me
    assert abs(me["exp"] - before - settings.jwt_ttl_minutes * 60) < 5
    assert decode_token(me["token"]) == {"sub": "admin", "role": "admin", "exp": me["exp"]}
    head, _, sig = me["token"].split(".")
    forged = encode_token({"sub": "admin", "role": "admin", "exp": me["exp"]}).split(".")[1]
    assert decode_token(f"{head}.{forged}.{sig[::-1]}") is None
    assert decode_token("not-a-token") is None
    assert decode_token(encode_token({"sub": "admin", "exp": int(time.time()) - 1})) is None
    for username, password in [("admin", "wrong"), ("nobody", "admin"), ("", "")]:
        assert login(c, username, password).status_code == 401

    admin_h = {"Authorization": f"Bearer {me['token']}"}
    clerk_h = {"Authorization": f"Bearer {login(c, 'umumi', 'umumi123').json()['token']}"}
    assert c.get("/admin/users").status_code == 401
    assert c.get("/admin/users", headers=clerk_h).status_code == 403
    users = c.get("/admin/users", headers=admin_h).json()
    assert len(users) == len(auth.DEMO_ACCOUNTS)

    new = {"username": "Kadr1", "name": "Kargüzar Kadrlar", "role": "clerk", "unit": "İnsan resursları şöbəsi", "password": "kadr1234"}
    assert c.post("/admin/users", json={**new, "unit": " "}, headers=admin_h).status_code == 400
    assert c.post("/admin/users", json={**new, "unit": "Olmayan şöbə"}, headers=admin_h).status_code == 400
    created = c.post("/admin/users", json=new, headers=admin_h).json()
    assert created["username"] == "kadr1"
    assert c.post("/admin/users", json=new, headers=admin_h).status_code == 400
    assert login(c, "kadr1", "kadr1234").status_code == 200

    assert c.patch(f"/admin/users/{created['id']}", json={"unit": "Olmayan şöbə"}, headers=admin_h).status_code == 400
    legacy = next(u for u in users if u["username"] == "umumi")
    assert c.patch(f"/admin/users/{legacy['id']}", json={"name": "Kargüzar Ümumi şöbə"}, headers=admin_h).status_code == 200
    assert c.patch(f"/admin/users/{created['id']}", json={"password": "yeni12345"}, headers=admin_h).status_code == 200
    assert login(c, "kadr1", "kadr1234").status_code == 401
    assert login(c, "kadr1", "yeni12345").status_code == 200
    assert c.patch(f"/admin/users/{created['id']}", json={"is_active": False}, headers=admin_h).json()["is_active"] is False
    assert login(c, "kadr1", "yeni12345").status_code == 401

    admin_id = next(u["id"] for u in users if u["username"] == "admin")
    assert c.patch(f"/admin/users/{admin_id}", json={"is_active": False}, headers=admin_h).status_code == 400
    assert c.patch(f"/admin/users/{admin_id}", json={"role": "clerk", "unit": "X"}, headers=admin_h).status_code == 400

    dept = c.get("/departments", headers=admin_h).json()[0]
    first, *rest = dept["executors"]
    kept = [{"id": e["id"], "name": e["name"], "title": e["title"]} for e in rest]
    body = {"name": dept["name"] + " şöbəsi", "executors": [
        {"id": first["id"], "name": first["name"] + " (müdir)", "title": "müdir"}, *kept,
        {"name": "Yeni İcraçı", "title": "mütəxəssis"},
    ]}
    r = c.patch(f"/departments/{dept['id']}", json=body, headers=admin_h)
    assert r.status_code == 200, r.text
    out = r.json()
    assert out["name"] == body["name"]
    assert [e["name"] for e in out["executors"]] == [first["name"] + " (müdir)", *(e["name"] for e in rest), "Yeni İcraçı"]
    other = c.get("/departments", headers=admin_h).json()[1]["name"]
    assert c.patch(f"/departments/{dept['id']}", json={"name": other}, headers=admin_h).status_code == 400

    without_new = [{"id": e["id"], "name": e["name"]} for e in out["executors"][:-1]]
    assert len(c.patch(f"/departments/{dept['id']}", json={"executors": without_new}, headers=admin_h).json()["executors"]) == len(without_new)

    db = SessionLocal()
    doc = Document(intake_number="T-1", text="x", status="sent")
    db.add(doc)
    db.flush()
    db.add(Assignment(document_id=doc.id, department_id=dept["id"], executor_id=first["id"], decided_by="user"))
    db.commit()
    db.close()
    assert c.patch(f"/departments/{dept['id']}", json={"executors": without_new[1:]}, headers=admin_h).status_code == 400
    assert len(c.get("/departments", headers=admin_h).json()[0]["executors"]) == len(without_new)

    print("auth tests ok")


if __name__ == "__main__":
    main()
