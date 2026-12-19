import json
import os
import sys
import urllib.error
import urllib.request

ROLES = {"Manheim666": "asif-habilov", "AyhanAghayev": "ayhan", "YunisSadig": "yunis", "hajizadaaa": "asif-hajizada"}


def cut(text, n):
    text = " ".join((text or "").split())
    return text if len(text) <= n else text[: n - 1] + "…"


def row(event, p):
    actor = p.get("sender", {}).get("login", "")
    if actor.endswith("[bot]"):
        return None
    who = ROLES.get(actor, "bot")
    repo_url = p.get("repository", {}).get("html_url", "")

    if event == "push":
        commits = p.get("commits") or []
        if not commits or p.get("deleted"):
            return None
        branch = p["ref"].removeprefix("refs/heads/")
        first = commits[-1]["message"].splitlines()[0]
        details = "\n".join(f"- {c['message'].splitlines()[0]}" for c in commits[-10:])
        return who, "push", f"{len(commits)} commit(s) to {branch}: {cut(first, 80)}", branch, details, p.get("compare") or repo_url

    if event == "pull_request":
        pr = p["pull_request"]
        action = p["action"]
        kind = "pull request"
        if action == "closed" and pr.get("merged"):
            action, kind = "merged", "merge"
        title = f"PR #{pr['number']} {action}: {cut(pr['title'], 80)}"
        details = f"{pr['head']['ref']} -> {pr['base']['ref']}. " + cut(pr.get("body"), 600)
        return who, kind, title, pr["head"]["ref"], details, pr["html_url"]

    if event == "issues":
        i, action = p["issue"], p["action"]
        extra = ""
        if action == "labeled":
            name = p.get("label", {}).get("name", "")
            if not name.startswith("status:"):
                return None
            extra = f" ({name})"
        elif action == "assigned":
            extra = f" ({p.get('assignee', {}).get('login')})"
        return who, "issue", f"Issue #{i['number']} {action}{extra}: {cut(i['title'], 80)}", "", "", i["html_url"]

    if event == "issue_comment":
        i, c = p["issue"], p["comment"]
        return who, "comment", f"Comment on #{i['number']}: {cut(i['title'], 60)}", "", cut(c.get("body"), 1500), c["html_url"]

    if event == "pull_request_review":
        r, pr = p["review"], p["pull_request"]
        state = (r.get("state") or "").lower()
        return who, "review", f"Review on PR #{pr['number']}: {state}", pr["head"]["ref"], cut(r.get("body"), 1500), r.get("html_url") or pr["html_url"]

    return None


def notion_body(db, r):
    who, kind, what, branch, details, link = r
    text = lambda s: [{"type": "text", "text": {"content": s[:2000]}}] if s else []
    props = {
        "What": {"title": text(what)},
        "Who": {"select": {"name": who}},
        "Kind": {"select": {"name": kind}},
        "Branch": {"rich_text": text(branch)},
        "Details": {"rich_text": text(details)},
    }
    if link:
        props["Link"] = {"url": link}
    return {"parent": {"database_id": db}, "properties": props}


def main():
    event = os.environ.get("GITHUB_EVENT_NAME", "")
    with open(os.environ["GITHUB_EVENT_PATH"], encoding="utf-8") as f:
        payload = json.load(f)
    r = row(event, payload)
    if r is None:
        print(f"skip {event}")
        return
    db = os.environ.get("NOTION_ACTIVITY_DB", "")
    token = os.environ.get("NOTION_TOKEN", "")
    body = notion_body(db, r)
    if "--dry" in sys.argv or not token or not db:
        print(("dry run" if "--dry" in sys.argv else "NOTION_TOKEN or NOTION_ACTIVITY_DB not set, skipping") + ":")
        print(json.dumps(body, ensure_ascii=False, indent=1))
        return
    req = urllib.request.Request(
        "https://api.notion.com/v1/pages",
        data=json.dumps(body).encode(),
        method="POST",
        headers={"Authorization": f"Bearer {token}", "Notion-Version": "2022-06-28", "Content-Type": "application/json"},
    )
    try:
        with urllib.request.urlopen(req, timeout=20) as resp:
            print("logged:", r[2], resp.status)
    except urllib.error.HTTPError as e:
        sys.exit(f"Notion error {e.code}: {e.read().decode()[:500]}")


if __name__ == "__main__":
    main()
