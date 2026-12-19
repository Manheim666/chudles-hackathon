import json, math, os, re, sys, urllib.request
from collections import Counter
from pathlib import Path

import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

sys.path.insert(0, str(Path(__file__).resolve().parent / "train"))
from compare import CANDIDATES

ROOT = Path(__file__).resolve().parents[1]
TAXONOMY = ROOT / "taxonomy.yaml"
OLLAMA = "http://localhost:11434/api/generate"
LLM_MODEL = os.getenv("ROUTER_LLM_MODEL", "gemma4:e4b")
LLM_TIMEOUT = float(os.getenv("ROUTER_LLM_TIMEOUT", "40"))
KEEP_ALIVE = os.getenv("OLLAMA_KEEP_ALIVE", "24h")
CLASSIFIER_THRESHOLD = 0.5
LLM_THRESHOLD = 0.99
EXAMPLES = 4
EXAMPLE_CHARS = 600
LETTER_CHARS = 2000
ZERO_SHOT_CHARS = 3000
VISION_TOKENS = 160


def departments():
    text = TAXONOMY.read_text(encoding="utf-8")
    return re.findall(r"- code: (\w+)\n\s+name: (.+)\n\s+description: (.+)", text)


def train(texts, labels, groups):
    size = Counter(groups)
    model = CANDIDATES["tfidf_words_lr"]()
    model.fit(texts, labels, logisticregression__sample_weight=np.array([1 / size[g] for g in groups]))
    retriever = TfidfVectorizer(ngram_range=(1, 2), sublinear_tf=True).fit(texts)
    return {"model": model, "classifier_threshold": CLASSIFIER_THRESHOLD, "llm_threshold": LLM_THRESHOLD,
            "llm_model": LLM_MODEL, "labels": list(model.classes_), "retriever": retriever,
            "examples": retriever.transform(texts), "example_texts": list(texts), "example_labels": list(labels)}


def similar_examples(bundle, text):
    similarity = cosine_similarity(bundle["retriever"].transform([text]), bundle["examples"])[0]
    return [(bundle["example_texts"][i], bundle["example_labels"][i]) for i in np.argsort(-similarity)[:EXAMPLES]]


def llm_prompt(letter, examples, depts):
    lines = "\n".join(f"{code}: {name}. {desc}" for code, name, desc in depts)
    task = f"Universitetə daxil olan məktubu düzgün şöbəyə yönləndir. Şöbələr:\n{lines}\n\n"
    if not letter:
        return task + ("Məktub şəkildədir (əl yazısı ola bilər). Əvvəlcə məktubda nə xahiş edildiyini bir qısa cümlə ilə yaz "
                       "(xahis), sonra şöbə kodunu seç. JSON qaytar.")
    if not examples:
        return task + f"Məktub:\n{letter[:ZERO_SHOT_CHARS]}\n\nYalnız şöbə kodunu JSON kimi qaytar."
    shown = "\n\n".join(f"Nümunə məktub:\n{text[:EXAMPLE_CHARS]}\nŞöbə: {label}" for text, label in examples)
    return (task + f"Əvvəl yönləndirilmiş oxşar məktublar:\n\n{shown}\n\n"
            f"Yeni məktub:\n{letter[:LETTER_CHARS]}\n\nYalnız şöbə kodunu JSON kimi qaytar.")


def ask_llm(letter, examples, depts=None, images=()):
    depts = depts or departments()
    department = {"department": {"type": "string", "enum": [d[0] for d in depts]}}
    schema = {"type": "object", "properties": department, "required": ["department"]}
    body = {"model": LLM_MODEL, "prompt": llm_prompt(letter, examples, depts), "format": schema, "stream": False,
            "think": False, "logprobs": True, "keep_alive": KEEP_ALIVE, "options": {"temperature": 0}}
    if images:
        schema["properties"] = {"xahis": {"type": "string"}, **department}
        schema["required"] = ["xahis", "department"]
        body["images"] = list(images)
        body["options"]["num_predict"] = VISION_TOKENS
    request = urllib.request.Request(OLLAMA, json.dumps(body).encode(), {"Content-Type": "application/json"})
    with urllib.request.urlopen(request, timeout=LLM_TIMEOUT) as response:
        reply = json.loads(response.read())
    code = json.loads(reply["response"])["department"]
    return code, code_confidence(reply, code)


def code_confidence(reply, code):
    text = reply["response"]
    start, position = text.index(code, text.index('"department"') + len('"department"')), 0
    for token in reply["logprobs"]:
        position += len(token["token"])
        if position > start:
            return math.exp(token["logprob"])
    return 0.0


def llm_decision(bundle, label, confidence, top_k):
    return {"label": label, "confidence": round(confidence, 3), "source": "llm",
            "needs_review": confidence < bundle.get("llm_threshold", LLM_THRESHOLD), "top_k": top_k}


def route(bundle, text, llm=ask_llm):
    proba = bundle["model"].predict_proba([text])[0]
    order = np.argsort(-proba)
    top_k = [{"label": bundle["labels"][i], "confidence": round(float(proba[i]), 3)} for i in order[:3]]
    if proba[order[0]] >= bundle["classifier_threshold"]:
        return {"label": top_k[0]["label"], "confidence": top_k[0]["confidence"], "source": "classifier",
                "needs_review": False, "top_k": top_k}
    try:
        label, confidence = llm(text, similar_examples(bundle, text))
    except (OSError, ValueError, KeyError):
        return {"label": top_k[0]["label"], "confidence": top_k[0]["confidence"], "source": "classifier",
                "needs_review": True, "top_k": top_k}
    return llm_decision(bundle, label, confidence, top_k)


def route_images(bundle, images, llm=ask_llm):
    try:
        label, confidence = llm("", [], images=images)
    except (OSError, ValueError, KeyError):
        return {"label": None, "confidence": 0.0, "source": "llm", "needs_review": True, "top_k": []}
    return llm_decision(bundle, label, confidence, [{"label": label, "confidence": round(confidence, 3)}])
