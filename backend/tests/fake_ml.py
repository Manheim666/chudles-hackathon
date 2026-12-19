"""TEST-ONLY stand-in for the ML service (ml/service.py). Not a model: it returns whatever `reply` holds.

In tests:  port = fake_ml.start(); fake_ml.reply["classify"] = {...}
By hand from backend/:  .venv/Scripts/python -m tests.fake_ml   (listens on 127.0.0.1:8001)
"""
import json
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

reply: dict = {
    "classify": {"label": "UMUMI", "name": "Ümumi şöbə", "confidence": 0.93, "source": "classifier",
                 "needs_review": False, "top_k": [{"label": "UMUMI", "confidence": 0.61},
                                                  {"label": "MALIYYE", "confidence": 0.2}],
                 "model_version": "fake"},
    "chat": {"answer": "Test cavabı [1].", "found": True,
             "sources": [{"n": 1, "document": "test.pdf", "section": "1. Ümumi", "excerpt": "Test."}],
             "model": "fake"},
    "status": 200,
    "delay": 0.0,
}
requests: list[dict] = []


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def do_GET(self):
        self._send(200, {"status": "ok", "model_version": "fake", "llm": "up"})

    def do_POST(self):
        requests.append(json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))) or b"{}"))
        time.sleep(reply["delay"])
        self._send(reply["status"], reply.get(self.path.strip("/"), {}))

    def _send(self, status: int, obj):
        body = json.dumps(obj, ensure_ascii=False).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


def start(port: int = 0) -> int:
    server = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server.server_address[1]


if __name__ == "__main__":
    print("TEST-ONLY fake ML service on 127.0.0.1:8001 — not a model. Ctrl+C to stop.")
    ThreadingHTTPServer(("127.0.0.1", 8001), Handler).serve_forever()
