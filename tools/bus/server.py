import argparse
import hmac
import json
import os
import sqlite3
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

BOARD_HTML = (Path(__file__).parent / "board.html").read_text(encoding="utf-8")

SCHEMA = """
create table if not exists messages(id integer primary key, ts real, sender text, recipient text, kind text, text text);
create table if not exists tasks(id integer primary key, ts real, title text, owner text, status text, depends text, note text, updated real);
create table if not exists locks(path text primary key, owner text, ts real, reason text);
"""


def norm_path(p):
    p = str(p).strip().replace("\\", "/")
    while p.startswith("./"):
        p = p[2:]
    return p


class Store:
    def __init__(self, path):
        self.db = sqlite3.connect(path, check_same_thread=False)
        self.db.row_factory = sqlite3.Row
        self.db.executescript(SCHEMA)
        self.lock = threading.Lock()

    def q(self, sql, args=()):
        with self.lock:
            cur = self.db.execute(sql, args)
            self.db.commit()
            return [dict(r) for r in cur.fetchall()], cur.lastrowid

    def post(self, sender, recipient, kind, text):
        _, rid = self.q(
            "insert into messages(ts,sender,recipient,kind,text) values(?,?,?,?,?)",
            (time.time(), sender, recipient or "all", kind or "note", text),
        )
        return rid


def make_handler(store, token):
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, format, *args):
            pass

        def send(self, code, body, ctype="application/json"):
            data = body if isinstance(body, bytes) else json.dumps(body, ensure_ascii=False).encode()
            self.send_response(code)
            self.send_header("Content-Type", ctype + "; charset=utf-8")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def authed(self):
            given = self.headers.get("Authorization", "").removeprefix("Bearer ").strip()
            if hmac.compare_digest(given.encode(), token.encode()):
                return True
            self.send(401, {"error": "bad token"})
            return False

        def body(self):
            n = int(self.headers.get("Content-Length") or 0)
            if n > 64_000:
                raise ValueError("body too large")
            return json.loads(self.rfile.read(n) or b"{}")

        def do_GET(self):
            url = urlparse(self.path)
            if url.path in ("/", "/board"):
                return self.send(200, BOARD_HTML.encode(), "text/html")
            if not self.authed():
                return
            qs = {k: v[0] for k, v in parse_qs(url.query).items()}
            if url.path == "/api/messages":
                after = int(qs.get("after", 0))
                role = qs.get("for")
                if role:
                    rows, _ = store.q(
                        "select * from messages where id>? and sender!=? and recipient in ('all',?) order by id",
                        (after, role, role),
                    )
                else:
                    rows, _ = store.q("select * from messages where id>? order by id", (after,))
                return self.send(200, rows[-200:])
            if url.path == "/api/tasks":
                rows, _ = store.q("select * from tasks order by status='done', id")
                return self.send(200, rows)
            if url.path == "/api/locks":
                rows, _ = store.q("select * from locks order by ts")
                return self.send(200, rows)
            self.send(404, {"error": "not found"})

        def do_POST(self):
            if not self.authed():
                return
            try:
                b = self.body()
            except (ValueError, json.JSONDecodeError) as e:
                return self.send(400, {"error": str(e)})
            who = str(b.get("who", "")).strip()
            if not who:
                return self.send(400, {"error": "who is required"})
            path = urlparse(self.path).path
            now = time.time()

            if path == "/api/messages":
                text = str(b.get("text", "")).strip()
                if not text:
                    return self.send(400, {"error": "text is required"})
                rid = store.post(who, b.get("to"), b.get("kind"), text[:4000])
                return self.send(201, {"id": rid})

            if path == "/api/tasks":
                title = str(b.get("title", "")).strip()
                if not title:
                    return self.send(400, {"error": "title is required"})
                owner = b.get("owner") or None
                _, tid = store.q(
                    "insert into tasks(ts,title,owner,status,depends,note,updated) values(?,?,?,?,?,?,?)",
                    (now, title, owner, "claimed" if owner else "open", b.get("depends") or "", "", now),
                )
                store.post(who, "all", "task", f"#{tid} added: {title}" + (f" (owner {owner})" if owner else ""))
                return self.send(201, {"id": tid})

            if path.startswith("/api/tasks/"):
                parts = path.split("/")
                if len(parts) != 5 or not parts[3].isdigit():
                    return self.send(404, {"error": "not found"})
                tid, action = int(parts[3]), parts[4]
                rows, _ = store.q("select * from tasks where id=?", (tid,))
                if not rows:
                    return self.send(404, {"error": f"no task #{tid}"})
                task = rows[0]
                note = str(b.get("note", ""))[:1000]
                if action == "claim":
                    if task["owner"] and task["owner"] != who and task["status"] != "done":
                        return self.send(409, {"error": f"#{tid} already claimed by {task['owner']}"})
                    store.q("update tasks set owner=?,status='claimed',updated=? where id=?", (who, now, tid))
                elif action in ("done", "blocked", "review", "open"):
                    owner = None if action == "open" else (task["owner"] or who)
                    store.q("update tasks set status=?,owner=?,note=?,updated=? where id=?", (action, owner, note, now, tid))
                else:
                    return self.send(404, {"error": f"unknown action {action}"})
                store.post(who, "all", "task", f"#{tid} {action}: {task['title']}" + (f" ({note})" if note else ""))
                return self.send(200, {"id": tid, "status": "claimed" if action == "claim" else action})

            if path == "/api/locks":
                p = norm_path(b.get("path", ""))
                if not p:
                    return self.send(400, {"error": "path is required"})
                rows, _ = store.q("select * from locks where path=?", (p,))
                if rows and rows[0]["owner"] != who:
                    return self.send(409, {"error": f"{p} locked by {rows[0]['owner']}", "lock": rows[0]})
                store.q("insert or replace into locks(path,owner,ts,reason) values(?,?,?,?)", (p, who, now, b.get("reason", "")))
                store.post(who, "all", "lock", f"locked {p}" + (f": {b['reason']}" if b.get("reason") else ""))
                return self.send(201, {"path": p})

            if path == "/api/unlock":
                p = norm_path(b.get("path", ""))
                rows, _ = store.q("select * from locks where path=?", (p,))
                if rows and rows[0]["owner"] != who and not b.get("force"):
                    return self.send(409, {"error": f"{p} locked by {rows[0]['owner']}; use force"})
                store.q("delete from locks where path=?", (p,))
                store.post(who, "all", "lock", f"unlocked {p}")
                return self.send(200, {"path": p})

            self.send(404, {"error": "not found"})

    return Handler


def main():
    ap = argparse.ArgumentParser(description="Chudles team bus")
    ap.add_argument("--host", default="0.0.0.0")
    ap.add_argument("--port", type=int, default=8765)
    ap.add_argument("--db", default=str(Path.home() / ".chudles-bus.sqlite3"))
    a = ap.parse_args()
    token = os.environ.get("CHUDLES_BUS_TOKEN", "")
    if len(token) < 12:
        raise SystemExit("Set CHUDLES_BUS_TOKEN to a shared secret of at least 12 characters.")
    server = ThreadingHTTPServer((a.host, a.port), make_handler(Store(a.db), token))
    print(f"bus on http://{a.host}:{a.port}  db={a.db}", flush=True)
    server.serve_forever()


if __name__ == "__main__":
    main()
