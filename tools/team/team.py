import argparse
import json
import os
import subprocess
import sys
import urllib.error
import urllib.request
from pathlib import Path

API = os.environ.get("NOTION_API", "https://api.notion.com/v1")
LOGINS = {"Manheim666": "asif-habilov", "AyhanAghayev": "ayhan", "YunisSadig": "yunis", "hajizadaaa": "asif-hajizada"}
ROLES = tuple(LOGINS.values())
KINDS = ("ask", "contract change", "blocker", "FYI")


def repo_root():
    env = os.environ.get("CLAUDE_PROJECT_DIR")
    if env:
        return Path(env)
    here = Path.cwd().resolve()
    for p in (here, *here.parents):
        if (p / ".git").exists():
            return p
    return Path(__file__).resolve().parents[2]


ROOT = repo_root()
CONF = ROOT / ".team-notion.json"


def config():
    c = json.loads(CONF.read_text(encoding="utf-8")) if CONF.exists() else {}
    c["token"] = os.environ.get("NOTION_TOKEN", c.get("token", ""))
    if not (c["token"] and c.get("activity") and c.get("questions")):
        raise SystemExit("Notion not set up. Run: python3 tools/team/team.py setup --token TOKEN --activity DB_ID --questions DB_ID")
    return c


def my_role():
    env = os.environ.get("TEAM_ROLE")
    if env:
        return env
    c = json.loads(CONF.read_text(encoding="utf-8")) if CONF.exists() else {}
    if c.get("role") in ROLES:
        return c["role"]
    try:
        login = subprocess.run(["gh", "api", "user", "--jq", ".login"], capture_output=True, text=True, timeout=10).stdout.strip()
    except (OSError, subprocess.TimeoutExpired):
        login = ""
    role = LOGINS.get(login)
    if not role:
        raise SystemExit(f"Cannot tell who you are: GitHub login is '{login}'. Run gh auth login or set TEAM_ROLE.")
    if CONF.exists():
        CONF.write_text(json.dumps({**c, "role": role}, indent=2), encoding="utf-8")
    return role


def call(c, method, path, body=None, timeout=10):
    req = urllib.request.Request(
        API + path,
        data=None if body is None else json.dumps(body).encode(),
        method=method,
        headers={"Authorization": f"Bearer {c['token']}", "Notion-Version": "2022-06-28", "Content-Type": "application/json"},
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return json.loads(r.read())
    except urllib.error.HTTPError as e:
        raise SystemExit(f"Notion error {e.code}: {e.read().decode()[:300]}")


def rich(s):
    return [{"type": "text", "text": {"content": s[:2000]}}] if s else []


def plain(prop):
    items = prop.get("title") or prop.get("rich_text") or []
    return "".join(i.get("plain_text") or i.get("text", {}).get("content", "") for i in items)


def sel(prop):
    return (prop.get("select") or prop.get("status") or {}).get("name", "")


def note(c, who, text, link=""):
    props = {"What": {"title": rich(text)}, "Who": {"select": {"name": who}}, "Kind": {"select": {"name": "note"}}}
    if link:
        props["Link"] = {"url": link}
    return call(c, "POST", "/pages", {"parent": {"database_id": c["activity"]}, "properties": props})


def ask(c, who, to, kind, text, issue=""):
    props = {
        "Question": {"title": rich(text)},
        "From": {"select": {"name": who}},
        "To": {"select": {"name": to}},
        "Kind": {"select": {"name": kind}},
    }
    if issue:
        props["GitHub issue"] = {"url": issue}
    return call(c, "POST", "/pages", {"parent": {"database_id": c["questions"]}, "properties": props})


def inbox(c, who):
    body = {
        "filter": {"and": [
            {"property": "Status", "status": {"does_not_equal": "Answered"}},
            {"or": [{"property": "To", "select": {"equals": who}}, {"property": "To", "select": {"equals": "everyone"}}]},
        ]},
        "sorts": [{"timestamp": "created_time", "direction": "ascending"}],
        "page_size": 50,
    }
    rows = call(c, "POST", f"/databases/{c['questions']}/query", body)["results"]
    return [r for r in rows if sel(r["properties"].get("From", {})) != who]


def activity_since(c, who, since, only_notes=False):
    conds = [{"timestamp": "created_time", "created_time": {"on_or_after": since}}]
    if only_notes:
        conds.append({"property": "Kind", "select": {"equals": "note"}})
    body = {"filter": {"and": conds}, "sorts": [{"timestamp": "created_time", "direction": "ascending"}], "page_size": 100}
    rows = call(c, "POST", f"/databases/{c['activity']}/query", body, timeout=6)["results"]
    return [r for r in rows if sel(r["properties"].get("Who", {})) != who]


def notes_since(c, who, since):
    return activity_since(c, who, since, only_notes=True)


def fmt_question(r):
    p = r["properties"]
    return f"[{r['id'][:8]}] {sel(p.get('From', {}))} -> {sel(p.get('To', {}))} ({sel(p.get('Kind', {})) or 'ask'}): {plain(p.get('Question', {}))}"


def fmt_activity(r):
    p = r["properties"]
    line = f"{r['created_time'][11:16]} {sel(p.get('Who', {}))} ({sel(p.get('Kind', {})) or 'note'}): {plain(p.get('What', {}))}"
    details = " ".join(plain(p.get("Details", {})).split())
    if details:
        line += " | " + (details if len(details) <= 200 else details[:199] + "…")
    return line


fmt_note = fmt_activity


def find_page(c, short):
    if len(short.replace("-", "")) == 32:
        return short
    for r in call(c, "POST", f"/databases/{c['questions']}/query", {"page_size": 100})["results"]:
        if r["id"].startswith(short):
            return r["id"]
    raise SystemExit(f"No question with id starting {short}")


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(prog="team", description="Write to and read from the team's Notion HQ")
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("setup")
    s.add_argument("--token", required=True)
    s.add_argument("--activity", required=True)
    s.add_argument("--questions", required=True)
    s = sub.add_parser("note", help="log something to the Activity log")
    s.add_argument("text", nargs="+")
    s.add_argument("--link", default="")
    s = sub.add_parser("ask", help="add a question for a teammate")
    s.add_argument("text", nargs="+")
    s.add_argument("--to", required=True, choices=(*ROLES, "everyone"))
    s.add_argument("--kind", default="ask", choices=KINDS)
    s.add_argument("--issue", default="")
    s = sub.add_parser("answer", help="answer a question and mark it Answered")
    s.add_argument("id")
    s.add_argument("text", nargs="+")
    sub.add_parser("inbox", help="open questions for me")
    a = ap.parse_args()

    if a.cmd == "setup":
        CONF.write_text(json.dumps({"token": a.token, "activity": a.activity.replace("-", ""), "questions": a.questions.replace("-", "")}, indent=2), encoding="utf-8")
        c = config()
        call(c, "GET", f"/databases/{c['activity']}")
        call(c, "GET", f"/databases/{c['questions']}")
        print(f"Notion connected. Saved in {CONF.name} (gitignored). Role: {my_role()}")
        return
    c = config()
    who = my_role()
    if a.cmd == "note":
        note(c, who, " ".join(a.text), a.link)
        print("logged")
    elif a.cmd == "ask":
        r = ask(c, who, a.to, a.kind, " ".join(a.text), a.issue)
        print(f"asked [{r['id'][:8]}]")
    elif a.cmd == "answer":
        pid = find_page(c, a.id)
        call(c, "PATCH", f"/pages/{pid}", {"properties": {"Answer": {"rich_text": rich(' '.join(a.text))}, "Status": {"status": {"name": "Answered"}}}})
        print("answered")
    elif a.cmd == "inbox":
        print("\n".join(fmt_question(r) for r in inbox(c, who)) or "no open questions for you")


if __name__ == "__main__":
    main()
