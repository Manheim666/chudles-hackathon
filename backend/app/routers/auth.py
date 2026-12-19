import base64
import hashlib
import hmac
import json
import time

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from ..config import settings

router = APIRouter(tags=["auth"])

# shortcut: demo accounts with plain passwords in code, move to the database with hashed passwords before real use.
DEMO_ACCOUNTS = [
    {"username": "admin", "password": "admin", "name": "Sistem Admini", "role": "admin", "unit": ""},
    {"username": "umumi", "password": "umumi123", "name": "Kargüzar Ümumi", "role": "clerk", "unit": "Ümumi şöbə"},
    {"username": "filologiya", "password": "filol123", "name": "Kargüzar Filologiya", "role": "clerk", "unit": "Filologiya fakültəsi"},
    {"username": "mexriyaz", "password": "mexri123", "name": "Kargüzar Mexanika", "role": "clerk", "unit": "Mexanika-riyaziyyat fakültəsi"},
    {"username": "maliyye", "password": "maliy123", "name": "Kargüzar Maliyyə", "role": "clerk", "unit": "Maliyyə"},
    {"username": "telebe", "password": "teleb123", "name": "Kargüzar Tələbə", "role": "clerk", "unit": "Tələbə işləri"},
]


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


class LoginIn(BaseModel):
    username: str
    password: str


@router.post("/auth/login")
def login(body: LoginIn):
    username = body.username.strip().lower()
    account = next((a for a in DEMO_ACCOUNTS if a["username"] == username
                    and hmac.compare_digest(a["password"].encode(), body.password.encode())), None)
    if not account:
        raise HTTPException(401, "İstifadəçi adı və ya şifrə yanlışdır")
    user = {k: account[k] for k in ("username", "name", "role", "unit")}
    exp = int(time.time()) + settings.jwt_ttl_minutes * 60
    return {**user, "exp": exp, "token": encode_token({"sub": username, "role": user["role"], "exp": exp})}
