"""Login and JWT tests.

Run from backend/:  .venv/Scripts/python -m tests.test_auth
Checks: right password gives a signed token that lives JWT_TTL_MINUTES, wrong
password is refused, and tampered or expired tokens do not decode.
"""
import time

from fastapi import HTTPException

from app.config import settings
from app.routers.auth import LoginIn, decode_token, encode_token, login


def main():
    before = time.time()
    out = login(LoginIn(username="  Admin ", password="admin123"))
    assert out["role"] == "admin" and "password" not in out
    assert abs(out["exp"] - before - settings.jwt_ttl_minutes * 60) < 5
    claims = decode_token(out["token"])
    assert claims == {"sub": "admin", "role": "admin", "exp": out["exp"]}

    head, body, sig = out["token"].split(".")
    forged = encode_token({"sub": "admin", "role": "admin", "exp": out["exp"]}).split(".")[1]
    assert decode_token(f"{head}.{forged}.{sig[::-1]}") is None
    assert decode_token("not-a-token") is None
    assert decode_token(encode_token({"sub": "admin", "exp": int(time.time()) - 1})) is None

    for username, password in [("admin", "wrong"), ("nobody", "admin123"), ("", "")]:
        try:
            login(LoginIn(username=username, password=password))
            raise AssertionError("login should fail")
        except HTTPException as e:
            assert e.status_code == 401

    print("auth tests ok")


if __name__ == "__main__":
    main()
