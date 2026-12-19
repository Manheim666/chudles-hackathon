"""TEST-ONLY stand-in for Ollama, for checking the UI (live reading, toasts) on a machine without a model.

It answers with keyword rules and fixed delays. It is NOT an AI and must never be used for demos,
screenshots or evaluation numbers. Stop it and run `python -m app.seed --reset` afterwards so no
documents processed by it stay in the database.

Run from backend/:  .venv/Scripts/python -m tests.fake_ollama   (listens on 127.0.0.1:11434)
"""
import json
import random
import re
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from app.config import settings

RULES = [
    ("Maliyyə departamenti", ["qrant", "maliyyə", "büdcə", "ödəniş"]),
    ("Tədris şöbəsi", ["tələbə", "yataqxana", "təqaüd"]),
    ("Ümumi şöbə", ["təmir", "istilik", "dam", "su "]),
    ("İnsan resursları şöbəsi", ["işə qəbul", "məzuniyyət", "əmək"]),
    ("Maliyyə departamenti", ["hesab-faktura", "faktura", "akt"]),
    ("Elm şöbəsi", ["konfrans", "elmi", "məqalə"]),
    ("Tədris şöbəsi", ["dərs", "cədvəl", "imtahan"]),
]


def guess(text: str, names: list[str]) -> str:
    low = text.lower()
    for dept, words in RULES:
        if dept in names and any(w in low for w in words):
            return dept
    return names[0]


def evidence(text: str) -> list[str]:
    words = [w for _, ws in RULES for w in ws if w in text.lower()]
    out = []
    for w in words[:3]:
        m = re.search(re.escape(w) + r"\w*(?:\s+\w+){0,2}", text, re.IGNORECASE)
        if m:
            out.append(m.group(0))
    return out


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def _send(self, obj):
        body = json.dumps(obj, ensure_ascii=False).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        self._send({"models": [{"name": settings.model_name}]})

    def do_POST(self):
        req = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        text = next((m["content"] for m in req["messages"] if m["role"] == "user" and m["content"].startswith("Sənəd")), "")
        fmt = req.get("format")
        if isinstance(fmt, dict) and "doc_type" in fmt.get("properties", {}):
            time.sleep(2.0)
            names = fmt["properties"]["department"]["enum"]
            first = text.split("\n\n", 1)[-1].strip().splitlines()
            content = {
                "doc_type": "Şikayət" if "şikayət" in text.lower() else "Müraciət",
                "subject": (first[1] if len(first) > 1 else first[0])[:80] if first else "Sənəd",
                "sender": first[-1][:60] if first else None, "outgoing_number": None,
                "doc_date": time.strftime("%Y-%m-%d"), "deadline": None,
                "summary": " ".join(first)[:160], "department": guess(text, names),
                "evidence": evidence(text), "urgency": "Təcili" if "təcili" in text.lower() else "Adi",
            }
        elif isinstance(fmt, dict):
            time.sleep(0.6)
            names = fmt["properties"]["department"]["enum"]
            content = {"department": guess(text, names) if random.random() < 0.8 else random.choice(names)}
        else:
            time.sleep(1.2)
            content = "Araşdırıb nəticə barədə məlumat verin. (TEST stub)"
        self._send({"message": {"content": content if isinstance(content, str) else json.dumps(content, ensure_ascii=False)}})


if __name__ == "__main__":
    print("TEST-ONLY fake Ollama on 127.0.0.1:11434 — not an AI. Ctrl+C to stop.")
    ThreadingHTTPServer(("127.0.0.1", 11434), Handler).serve_forever()
