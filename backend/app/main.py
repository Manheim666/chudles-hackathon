import asyncio
import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import select

from . import mail
from .ai import pipeline
from .config import settings
from .db import SessionLocal
from .models import Document
from .routers import admin, auth, chat, documents
from .routers.auth import decode_token
from .seed import seed
from .ws import hub

logging.basicConfig(level=logging.INFO)
log = logging.getLogger("mail")


async def check_mail_once():
    if not mail.configured():
        return
    db = SessionLocal()
    try:
        got = await documents.import_unread_mail(db)
        if got["documents"]:
            log.info("mail: %d new documents from %d messages", got["documents"], got["messages"])
    except Exception as e:
        log.warning("mail check failed: %s", getattr(e, "detail", e))
    finally:
        db.close()


async def poll_mail():
    while True:
        await asyncio.sleep(settings.mail_poll_seconds)
        await check_mail_once()


@asynccontextmanager
async def lifespan(app: FastAPI):
    seed()
    # Documents left mid-processing by a restart go back in the queue.
    db = SessionLocal()
    try:
        auth.seed_users(db)
        for doc_id in db.scalars(select(Document.id).where(Document.status == "processing")):
            pipeline.enqueue(doc_id)
    finally:
        db.close()
    tasks = [asyncio.create_task(pipeline.worker())]
    if settings.mail_poll_seconds > 0:
        tasks.append(asyncio.create_task(poll_mail()))
    yield
    for task in tasks:
        task.cancel()


app = FastAPI(title="Sənəd Yönləndir API", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_origin_regex=settings.cors_origin_regex,
    allow_methods=["*"],
    allow_headers=["*"],
)
app.include_router(documents.router)
app.include_router(admin.router)
app.include_router(auth.router)
app.include_router(chat.router)


@app.websocket("/ws")
async def ws_endpoint(ws: WebSocket, token: str = ""):
    if not (decode_token(token) or {}).get("sub"):
        await ws.close(code=1008)
        return
    await hub.connect(ws)
    try:
        while True:
            await ws.receive_text()  # keep-alive pings from the client
    except WebSocketDisconnect:
        hub.disconnect(ws)
