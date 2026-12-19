import os, sys, urllib.request
from pathlib import Path

import joblib
from fastapi import FastAPI
from pydantic import BaseModel, Field

ML = Path(__file__).resolve().parent
sys.path.insert(0, str(ML))
sys.path.insert(0, str(ML / "train"))
from compare import normalize
from router import OLLAMA, departments, route

BUNDLE_PATH = Path(os.getenv("ROUTER_BUNDLE", ML / "models" / "router.joblib"))
NAMES = {code: name for code, name, _ in departments()}

app = FastAPI(title="Chudles ML service")
bundle = joblib.load(BUNDLE_PATH)


class ClassifyRequest(BaseModel):
    text: str = Field(min_length=1, max_length=200_000)


@app.post("/classify")
def classify(request: ClassifyRequest):
    result = route(bundle, normalize(request.text))
    return {**result, "name": NAMES.get(result["label"], result["label"]), "model_version": bundle.get("commit", "")}


@app.get("/health")
def health():
    try:
        with urllib.request.urlopen(OLLAMA.replace("/api/generate", "/api/tags"), timeout=2):
            llm = "up"
    except OSError:
        llm = "down"
    return {"status": "ok", "model_version": bundle.get("commit", ""), "llm": llm}
