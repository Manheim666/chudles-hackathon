import functools, os, sys, threading, urllib.request
from pathlib import Path

import joblib
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field

ML = Path(__file__).resolve().parent
sys.path.insert(0, str(ML))
sys.path.insert(0, str(ML / "train"))
sys.path.insert(0, str(ML / "chat"))
from compare import normalize
from rag import answer as chat_answer, build_index
from router import OLLAMA, departments, route

BUNDLE_PATH = Path(os.getenv("ROUTER_BUNDLE", ML / "models" / "router.joblib"))
NAMES = {code: name for code, name, _ in departments()}
CHAT_MODEL = os.getenv("CHAT_MODEL", "gemma4:e4b")
CHAT_DOCS = [Path(p) for p in os.getenv("CHAT_DOCS", "").split(os.pathsep) if p]
CHAT_DOWN = "Çatbot hazırda əlçatan deyil. Bir az sonra yenidən yoxlayın."

app = FastAPI(title="Chudles ML service")
bundle = joblib.load(BUNDLE_PATH)


class ClassifyRequest(BaseModel):
    text: str = Field(min_length=1, max_length=200_000)


@app.post("/classify")
def classify(request: ClassifyRequest):
    result = route(bundle, normalize(request.text))
    return {**result, "name": NAMES.get(result["label"], result["label"]), "model_version": bundle.get("commit", "")}


class ChatRequest(BaseModel):
    question: str = Field(min_length=1, max_length=1000)


@functools.cache
def chat_index():
    return build_index(CHAT_DOCS)


if CHAT_DOCS:
    threading.Thread(target=chat_index, daemon=True).start()


@app.post("/chat")
def chat(request: ChatRequest):
    if not CHAT_DOCS:
        raise HTTPException(503, CHAT_DOWN)
    try:
        result = chat_answer(chat_index(), request.question.strip(), CHAT_MODEL)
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
    return {"status": "ok", "model_version": bundle.get("commit", ""), "llm": llm}
