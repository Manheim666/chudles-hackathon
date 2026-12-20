import functools, os, sys, threading, urllib.request
from pathlib import Path

import joblib
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field, model_validator

ML = Path(__file__).resolve().parent
sys.path.insert(0, str(ML))
sys.path.insert(0, str(ML / "train"))
sys.path.insert(0, str(ML / "chat"))
from compare import normalize
from rag import answer as chat_answer, build_index, warm_up
from router import OLLAMA, departments, route, route_images

BUNDLE_PATH = Path(os.getenv("ROUTER_BUNDLE", ML / "models" / "router.joblib"))
NAMES = {code: name for code, name, _ in departments()}
CHAT_MODEL = os.getenv("CHAT_MODEL", "gemma4:e4b")
CHAT_DOCS = [Path(p) for p in os.getenv("CHAT_DOCS", "").split(os.pathsep) if p]
CHAT_CACHE = Path(os.getenv("CHAT_INDEX_CACHE", CHAT_DOCS[0].parent / "index_cache.json")) if CHAT_DOCS else None
CHAT_DOWN = "Çatbot hazırda əlçatan deyil. Bir az sonra yenidən yoxlayın."
CHAT_WARMING = "Çatbot sənədləri hazırlayır. Bir neçə dəqiqə sonra yenidən yoxlayın."
INDEX_WAIT_S = 5

app = FastAPI(title="Chudles ML service")
bundle = joblib.load(BUNDLE_PATH)


THRESHOLDS = ("classifier_threshold", "llm_threshold")


class ClassifyRequest(BaseModel):
    text: str = Field("", max_length=200_000)
    images: list[str] = Field(default_factory=list, max_length=4)
    classifier_threshold: float | None = Field(None, ge=0, le=1)
    llm_threshold: float | None = Field(None, ge=0, le=1)

    @model_validator(mode="after")
    def text_or_images(self):
        if not self.text.strip() and not self.images:
            raise ValueError("text or images is required")
        return self


@app.post("/classify")
def classify(request: ClassifyRequest):
    text = request.text.strip()
    chosen = {k: v for k in THRESHOLDS if (v := getattr(request, k)) is not None}
    active = {**bundle, **chosen}
    result = route(active, normalize(text)) if text else route_images(active, request.images)
    return {**result, "name": NAMES.get(result["label"], result["label"]), "model_version": bundle.get("commit", "")}


class ChatRequest(BaseModel):
    question: str = Field(min_length=1, max_length=1000)


index_lock = threading.Lock()


@functools.cache
def chat_index():
    return build_index(CHAT_DOCS, CHAT_CACHE)


def prepare_chat():
    with index_lock:
        chat_index()
    warm_up(CHAT_MODEL)


if CHAT_DOCS:
    threading.Thread(target=prepare_chat, daemon=True).start()


@app.post("/chat")
def chat(request: ChatRequest):
    if not CHAT_DOCS:
        raise HTTPException(503, CHAT_DOWN)
    if not index_lock.acquire(timeout=INDEX_WAIT_S):
        raise HTTPException(503, CHAT_WARMING)
    try:
        index = chat_index()
    except OSError:
        raise HTTPException(503, CHAT_DOWN)
    finally:
        index_lock.release()
    try:
        result = chat_answer(index, request.question.strip(), CHAT_MODEL)
    except OSError:
        raise HTTPException(503, CHAT_DOWN)
    return {"answer": result["answer"], "found": result["found"], "sources": result["sources"], "model": CHAT_MODEL}


@app.get("/health")
def health():
    try:
        with urllib.request.urlopen(OLLAMA.replace("/api/generate", "/api/tags"), timeout=2):
            llm = "up"
    except OSError:
        llm = "down"
    return {"status": "ok", "model_version": bundle.get("commit", ""), "llm": llm,
            **{k: bundle.get(k) for k in THRESHOLDS}}
