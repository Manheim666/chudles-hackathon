import base64
import hashlib
import hmac
import json
import secrets
import time
from typing import Literal

from fastapi import APIRouter, Depends, Header, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..config import settings
from ..db import get_db
from ..models import Department, User

router = APIRouter(tags=["auth"])

# shortcut: first-run accounts with known passwords; change them in the admin panel before real use.
DEMO_ACCOUNTS = [
    {"username": "admin", "password": "admin", "name": "Sistem Admini", "role": "admin", "unit": ""},
    {"username": "umumi", "password": "umumi123", "name": "Kargüzar Ümumi", "role": "clerk", "unit": "Ümumi şöbə"},
    {"username": "filologiya", "password": "filol123", "name": "Kargüzar Filologiya", "role": "clerk", "unit": "Filologiya fakültəsi"},
    {"username": "mexriyaz", "password": "mexri123", "name": "Kargüzar Mexanika", "role": "clerk", "unit": "Mexanika-riyaziyyat fakültəsi"},
    {"username": "maliyye", "password": "maliy123", "name": "Kargüzar Maliyyə", "role": "clerk", "unit": "Maliyyə departamenti"},
    {"username": "telebe", "password": "teleb123", "name": "Kargüzar Tədris", "role": "clerk", "unit": "Tədris şöbəsi"},
]

PBKDF2_ROUNDS = 200_000


def hash_password(password: str) -> str:
    salt = secrets.token_hex(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode(), salt.encode(), PBKDF2_ROUNDS).hex()
    return f"pbkdf2${PBKDF2_ROUNDS}${salt}${digest}"


def verify_password(password: str, stored: str) -> bool:
    try:
        _, rounds, salt, digest = stored.split("$")
        candidate = hashlib.pbkdf2_hmac("sha256", password.encode(), salt.encode(), int(rounds)).hex()
    except ValueError:
        return False
    return hmac.compare_digest(candidate, digest)


def seed_users(db: Session) -> None:
    if db.scalar(select(User.id).limit(1)):
        return
    for a in DEMO_ACCOUNTS:
        db.add(User(username=a["username"], name=a["name"], role=a["role"], unit=a["unit"],
                    password_hash=hash_password(a["password"])))
    db.commit()


def _b64(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode()


def _unb64(text: str) -> bytes:
    return base64.urlsafe_b64decode(text + "=" * (-len(text) % 4))


def _sign(message: str) -> str:
    return _b64(hmac.new(settings.jwt_secret.encode(), message.encode(), hashlib.sha256).digest())


def encode_token(claims: dict) -> str:
    head = _b64(json.dumps({"alg": "HS256", "typ": "JWT"}).encode())
    body = _b64(json.dumps(claims).encode())
    return f"{head}.{body}.{_sign(f'{head}.{body}')}"


def decode_token(token: str) -> dict | None:
    try:
        head, body, signature = token.split(".")
        if not hmac.compare_digest(signature, _sign(f"{head}.{body}")):
            return None
        claims = json.loads(_unb64(body))
    except ValueError:
        return None
    return claims if claims.get("exp", 0) > time.time() else None


def require_user(authorization: str = Header(default=""), db: Session = Depends(get_db)) -> User:
    claims = decode_token(authorization.removeprefix("Bearer ").strip())
    if not claims:
        raise HTTPException(401, "Sessiyanın vaxtı bitib, yenidən daxil olun")
    user = db.scalar(select(User).where(User.username == claims.get("sub")))
    if not user or not user.is_active:
        raise HTTPException(401, "Sessiyanın vaxtı bitib, yenidən daxil olun")
    return user


def require_admin(user: User = Depends(require_user)) -> User:
    if user.role != "admin":
        raise HTTPException(403, "Bu əməliyyat yalnız admin üçündür")
    return user


def _user_out(u: User) -> dict:
    return {"id": u.id, "username": u.username, "name": u.name, "role": u.role, "unit": u.unit, "is_active": u.is_active}


class LoginIn(BaseModel):
    username: str
    password: str


@router.post("/auth/login")
def login(body: LoginIn, db: Session = Depends(get_db)):
    user = db.scalar(select(User).where(User.username == body.username.strip().lower()))
    if not user or not user.is_active or not verify_password(body.password, user.password_hash):
        raise HTTPException(401, "İstifadəçi adı və ya şifrə yanlışdır")
    exp = int(time.time()) + settings.jwt_ttl_minutes * 60
    out = {k: v for k, v in _user_out(user).items() if k in ("username", "name", "role", "unit")}
    return {**out, "exp": exp, "token": encode_token({"sub": user.username, "role": user.role, "exp": exp})}


Role = Literal["admin", "clerk"]


class UserIn(BaseModel):
    username: str = Field(min_length=3, max_length=60, pattern=r"^[a-zA-Z0-9._-]+$")
    name: str = Field(min_length=2, max_length=120)
    role: Role = "clerk"
    unit: str = Field(default="", max_length=120)
    password: str = Field(min_length=4, max_length=200)


class UserPatch(BaseModel):
    name: str | None = Field(default=None, min_length=2, max_length=120)
    role: Role | None = None
    unit: str | None = Field(default=None, max_length=120)
    password: str | None = Field(default=None, min_length=4, max_length=200)
    is_active: bool | None = None


def _check_unit(role: str, unit: str, db: Session) -> None:
    if role != "clerk":
        return
    if not unit.strip():
        raise HTTPException(400, "Kargüzar üçün şöbə seçin")
    if not db.scalar(select(Department.id).where(Department.name == unit.strip())):
        raise HTTPException(400, "Belə şöbə yoxdur")


@router.get("/admin/users")
def list_users(_: User = Depends(require_admin), db: Session = Depends(get_db)):
    return [_user_out(u) for u in db.scalars(select(User).order_by(User.id))]


@router.post("/admin/users")
def create_user(body: UserIn, _: User = Depends(require_admin), db: Session = Depends(get_db)):
    username = body.username.lower()
    if db.scalar(select(User.id).where(User.username == username)):
        raise HTTPException(400, "Bu istifadəçi adı artıq var")
    _check_unit(body.role, body.unit, db)
    user = User(username=username, name=body.name.strip(), role=body.role,
                unit=body.unit.strip() if body.role == "clerk" else "", password_hash=hash_password(body.password))
    db.add(user)
    db.commit()
    return _user_out(user)


@router.patch("/admin/users/{user_id}")
def update_user(user_id: int, body: UserPatch, me: User = Depends(require_admin), db: Session = Depends(get_db)):
    user = db.get(User, user_id)
    if not user:
        raise HTTPException(404, "İstifadəçi tapılmadı")
    loses_admin = user.role == "admin" and user.is_active and (body.role == "clerk" or body.is_active is False)
    if loses_admin:
        if user.id == me.id:
            raise HTTPException(400, "Öz admin hüququnuzu əlinizdən ala bilməzsiniz")
        if db.scalar(select(func.count()).where(User.role == "admin", User.is_active)) <= 1:
            raise HTTPException(400, "Ən azı bir aktiv admin qalmalıdır")
    role = body.role or user.role
    unit = user.unit if body.unit is None else body.unit.strip()
    if role == "clerk" and (unit != user.unit or user.role != "clerk"):
        _check_unit(role, unit, db)
    if body.name is not None:
        user.name = body.name.strip()
    if body.is_active is not None:
        user.is_active = body.is_active
    if body.password:
        user.password_hash = hash_password(body.password)
    user.role, user.unit = role, unit if role == "clerk" else ""
    db.commit()
    return _user_out(user)
