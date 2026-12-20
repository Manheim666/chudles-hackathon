import time
from collections import defaultdict, deque
from typing import Annotated

import httpx
from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, StringConstraints

from sqlalchemy.orm import Session

from ..config import settings
from ..db import get_db
from ..services import app_config

router = APIRouter(tags=["chat"])

QUESTIONS_PER_MINUTE = 20
CHAT_TIMEOUT_S = 30
_asked_at: dict[str, deque[float]] = defaultdict(deque)


class ChatIn(BaseModel):
    question: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=1000)]


def _too_many(ip: str) -> bool:
    now = time.monotonic()
    times = _asked_at[ip]
    while times and now - times[0] >= 60:
        times.popleft()
    if len(times) >= QUESTIONS_PER_MINUTE:
        return True
    times.append(now)
    return False


CHAT_DISABLED = "Çatbot hazırda söndürülüb."


@router.get("/chat/status")
def chat_status(db: Session = Depends(get_db)):
    return {"enabled": app_config(db)["chat_enabled"]}


@router.post("/chat")
async def chat(body: ChatIn, request: Request, db: Session = Depends(get_db)):
    if not app_config(db)["chat_enabled"]:
        raise HTTPException(503, CHAT_DISABLED)
    if _too_many(request.client.host if request.client else ""):
        raise HTTPException(429, "Çox sual göndərdiniz. Bir dəqiqə sonra yenidən yoxlayın.")
    try:
        async with httpx.AsyncClient(timeout=CHAT_TIMEOUT_S) as client:
            r = await client.post(f"{settings.ml_url}/chat", json={"question": body.question})
        if r.status_code == 503 and isinstance(_detail(r), str):
            raise HTTPException(503, _detail(r))
        r.raise_for_status()
        return r.json()
    except (httpx.HTTPError, ValueError):
        raise HTTPException(503, "Çatbot hazırda əlçatan deyil. Bir az sonra yenidən yoxlayın.")


def _detail(r: httpx.Response):
    try:
        return r.json().get("detail")
    except ValueError:
        return None
