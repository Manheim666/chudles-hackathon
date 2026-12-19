import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import notion_activity
import team
import updates
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

PR = {"number": 7, "title": "Add routes", "merged": True, "html_url": "https://x/pr/7", "head": {"ref": "ayhan"}, "base": {"ref": "main"}, "body": "Closes #3"}


class NotionRowTest(unittest.TestCase):
    def test_push(self):
        p = {"sender": {"login": "AyhanAghayev"}, "ref": "refs/heads/ayhan", "compare": "https://x/c", "repository": {"html_url": "https://x"},
             "commits": [{"message": "feat(api): add routes\n\nbody"}, {"message": "test(api): routes"}]}
        who, kind, what, branch, details, link = notion_activity.row("push", p)
        self.assertEqual((who, kind, branch, link), ("ayhan", "push", "ayhan", "https://x/c"))
        self.assertIn("2 commit(s) to ayhan", what)
        self.assertIn("- feat(api): add routes", details)

    def test_merge(self):
        r = notion_activity.row("pull_request", {"sender": {"login": "Manheim666"}, "action": "closed", "pull_request": PR})
        self.assertEqual(r[0:2], ("asif-habilov", "merge"))
        self.assertIn("PR #7 merged", r[2])

    def test_skips(self):
        self.assertIsNone(notion_activity.row("issues", {"sender": {"login": "github-actions[bot]"}, "action": "assigned", "issue": {}}))
        self.assertIsNone(notion_activity.row("issues", {"sender": {"login": "YunisSadig"}, "action": "labeled", "label": {"name": "owner:yunis"}, "issue": {"number": 1, "title": "t", "html_url": "u"}}))
        self.assertIsNone(notion_activity.row("push", {"sender": {"login": "YunisSadig"}, "ref": "refs/heads/yunis", "commits": []}))

    def test_status_label_and_body(self):
        r = notion_activity.row("issues", {"sender": {"login": "hajizadaaa"}, "action": "labeled", "label": {"name": "status:blocked"},
                                           "issue": {"number": 9, "title": "Wireframes", "html_url": "https://x/i/9"}})
        self.assertEqual(r[0], "asif-hajizada")
        body = notion_activity.notion_body("db1", r)
        self.assertEqual(body["parent"], {"database_id": "db1"})
        self.assertEqual(body["properties"]["Who"]["select"]["name"], "asif-hajizada")
        self.assertEqual(body["properties"]["Branch"]["rich_text"], [])
        self.assertIn("status:blocked", body["properties"]["What"]["title"][0]["text"]["content"])

    def test_dry_run_without_token(self):
        with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False) as f:
            json.dump({"sender": {"login": "YunisSadig"}, "action": "created", "issue": {"number": 4, "title": "UI"}, "comment": {"body": "done", "html_url": "u"}}, f)
        env = {**os.environ, "GITHUB_EVENT_NAME": "issue_comment", "GITHUB_EVENT_PATH": f.name, "NOTION_TOKEN": "", "NOTION_ACTIVITY_DB": ""}
        out = subprocess.run([sys.executable, str(Path(__file__).parent / "notion_activity.py")], env=env, capture_output=True, text=True)
        self.assertEqual(out.returncode, 0)
        self.assertIn("skipping", out.stdout)
        os.unlink(f.name)


class UpdatesTest(unittest.TestCase):
    def ev(self, t, payload, who="YunisSadig"):
        return {"type": t, "payload": payload, "actor": {"login": who}, "created_at": "2026-12-19T10:42:00Z", "id": "1"}

    def test_describe(self):
        self.assertEqual(updates.describe(self.ev("PushEvent", {"ref": "refs/heads/yunis", "commits": [{"message": "feat(frontend): inbox"}]})),
                         "10:42 YunisSadig pushed 1 commit(s) to yunis: feat(frontend): inbox")
        self.assertIn("merged PR #7", updates.describe(self.ev("PullRequestEvent", {"action": "closed", "pull_request": PR})))
        self.assertIn("+status:review", updates.describe(self.ev("IssuesEvent", {"action": "labeled", "label": {"name": "status:review"}, "issue": {"number": 2, "title": "x"}})))
        self.assertIsNone(updates.describe(self.ev("WatchEvent", {})))


class FakeNotion(BaseHTTPRequestHandler):
    pages = []

    def log_message(self, *a):
        pass

    def reply(self, obj):
        data = json.dumps(obj).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        self.wfile.write(data)

    def body(self):
        return json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))) or b"{}")

    def do_GET(self):
        self.reply({"object": "database"})

    def do_POST(self):
        b = self.body()
        if self.path == "/pages":
            pid = f"{len(self.pages):08d}-aaaa-bbbb-cccc-dddddddddddd"
            row = {"id": pid, "created_time": f"2026-12-19T10:{len(self.pages):02d}:00.000Z", "db": b["parent"]["database_id"], "properties": {}}
            for k, v in b["properties"].items():
                if "title" in v or "rich_text" in v:
                    key = "title" if "title" in v else "rich_text"
                    row["properties"][k] = {key: [{"plain_text": i["text"]["content"]} for i in v[key]]}
                else:
                    row["properties"][k] = v
            self.pages.append(row)
            return self.reply(row)
        db = self.path.split("/")[2]
        rows = [r for r in self.pages if r["db"] == db]
        flat = json.dumps(b.get("filter", {}))
        if '"note"' in flat:
            rows = [r for r in rows if r["properties"].get("Kind", {}).get("select", {}).get("name") == "note"]
        for f in b.get("filter", {}).get("and", []):
            ct = f.get("created_time", {})
            if "after" in ct:
                rows = [r for r in rows if r["created_time"] > ct["after"]]
            if "on_or_after" in ct:
                rows = [r for r in rows if r["created_time"] >= ct["on_or_after"]]
        if "does_not_equal" in flat:
            rows = [r for r in rows if r["properties"].get("Status", {}).get("status", {}).get("name") != "Answered"]
        self.reply({"results": rows})

    def do_PATCH(self):
        b = self.body()
        pid = self.path.split("/")[2]
        for r in self.pages:
            if r["id"] == pid:
                r["properties"].update(b["properties"])
        self.reply({"ok": True})


class TeamNotionTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.srv = HTTPServer(("127.0.0.1", 0), FakeNotion)
        threading.Thread(target=cls.srv.serve_forever, daemon=True).start()
        cls.c = {"token": "t", "activity": "act", "questions": "qs"}
        team.API = f"http://127.0.0.1:{cls.srv.server_port}"

    @classmethod
    def tearDownClass(cls):
        cls.srv.shutdown()

    def test_flow(self):
        team.note(self.c, "yunis", "decided at the table: Mantine")
        team.note(self.c, "ayhan", "my own note")
        q = team.ask(self.c, "yunis", "ayhan", "contract change", "add field 'deadline' to /documents?")
        team.ask(self.c, "ayhan", "yunis", "ask", "own question to yunis")
        notes = team.notes_since(self.c, "ayhan", "2026-12-19T00:00:00Z")
        self.assertEqual([team.fmt_note(r) for r in notes], ["10:00 yunis (note): decided at the table: Mantine"])
        box = team.inbox(self.c, "ayhan")
        self.assertEqual(len(box), 1)
        self.assertIn("yunis -> ayhan (contract change): add field 'deadline'", team.fmt_question(box[0]))
        team.call(self.c, "PATCH", f"/pages/{team.find_page(self.c, q['id'][:8])}", {"properties": {"Status": {"status": {"name": "Answered"}}}})
        self.assertEqual(team.inbox(self.c, "ayhan"), [])

    def test_hook_lines(self):
        os.environ["TEAM_ROLE"] = "asif-hajizada"
        old = team.config
        team.config = lambda: self.c
        try:
            FakeNotion.pages.clear()
            team.note(self.c, "yunis", "theme colours agreed")
            team.ask(self.c, "yunis", "everyone", "FYI", "editing docker-compose.yml: add redis")
            s = {}
            orig_exists = type(team.CONF).exists
            type(team.CONF).exists = lambda self: True
            try:
                first = updates.notion_lines(s, False)
                second = updates.notion_lines(s, False)
            finally:
                type(team.CONF).exists = orig_exists
        finally:
            team.config = old
            del os.environ["TEAM_ROLE"]
        self.assertEqual(first, ["10:00 yunis (note): theme colours agreed", first[1]])
        self.assertTrue(first[1].startswith("OPEN QUESTION"))
        self.assertEqual(second, [])

    def test_hook_reads_github_rows_from_notion(self):
        FakeNotion.pages.clear()
        team.call(self.c, "POST", "/pages", {"parent": {"database_id": "act"}, "properties": {
            "What": {"title": team.rich("PR #7 merged: Add routes")}, "Who": {"select": {"name": "ayhan"}},
            "Kind": {"select": {"name": "merge"}}, "Details": {"rich_text": team.rich("ayhan -> main. Closes #3")}}})
        team.note(self.c, "yunis", "same minute note")
        FakeNotion.pages[1]["created_time"] = FakeNotion.pages[0]["created_time"]
        rows = team.activity_since(self.c, "yunis", "2026-12-19T00:00:00Z")
        self.assertEqual([team.fmt_activity(r) for r in rows], ["10:00 ayhan (merge): PR #7 merged: Add routes | ayhan -> main. Closes #3"])
        os.environ["TEAM_ROLE"] = "asif-habilov"
        old, team.config = team.config, (lambda: self.c)
        orig = type(team.CONF).exists
        type(team.CONF).exists = lambda self: True
        try:
            s = {}
            first = updates.notion_lines(s, False)
            team.note(self.c, "ayhan", "late note in the same minute")
            FakeNotion.pages[-1]["created_time"] = FakeNotion.pages[0]["created_time"]
            second = updates.notion_lines(s, False)
        finally:
            type(team.CONF).exists = orig
            team.config = old
            del os.environ["TEAM_ROLE"]
        self.assertEqual(len(first), 2)
        self.assertEqual(second, ["10:00 ayhan (note): late note in the same minute"])


class MatchTest(unittest.TestCase):
    def test_keys_match_action_rows(self):
        now = updates.datetime(2026, 12, 19, 12, 0, tzinfo=updates.timezone.utc)
        at = "2026-12-19T11:50:00Z"
        ev = lambda t, p, who="AyhanAghayev": {"type": t, "payload": p, "actor": {"login": who}, "created_at": at, "id": "1"}
        push = {"sender": {"login": "AyhanAghayev"}, "ref": "refs/heads/ayhan", "compare": "https://github.com/o/r/compare/aaaaaaaaaaaa...bbbbbbbbbbbb",
                "repository": {"html_url": "https://github.com/o/r"}, "commits": [{"message": "feat(api): x"}]}
        pr = {"sender": {"login": "AyhanAghayev"}, "action": "closed", "pull_request": dict(PR, number=7)}
        com = {"sender": {"login": "YunisSadig"}, "action": "created", "issue": {"number": 4, "title": "UI"}, "comment": {"body": "ok", "html_url": "https://x/c/1"}}
        lab = {"sender": {"login": "YunisSadig"}, "action": "labeled", "label": {"name": "status:blocked"}, "issue": {"number": 9, "title": "t", "html_url": "u"}}
        rows = []
        for name, payload in (("push", push), ("pull_request", pr), ("issue_comment", com), ("issues", lab)):
            body = notion_activity.notion_body("db", notion_activity.row(name, payload))
            props = {k: ({"title": [{"plain_text": v["title"][0]["text"]["content"]}]} if "title" in v else v) for k, v in body["properties"].items()}
            rows.append({"properties": props})
        events = [ev("PushEvent", {"ref": "refs/heads/ayhan", "head": "bbbbbbbbbbbbffff", "before": "aaaa"}),
                  ev("PullRequestEvent", {"action": "closed", "number": 7, "pull_request": {"number": 7}}),
                  ev("IssueCommentEvent", {"action": "created", "issue": {"number": 4}, "comment": {"html_url": "https://x/c/1"}}, "YunisSadig"),
                  ev("IssuesEvent", {"action": "labeled", "label": {"name": "status:blocked"}, "issue": {"number": 9}}, "YunisSadig"),
                  ev("IssuesEvent", {"action": "labeled", "label": {"name": "owner:yunis"}, "issue": {"number": 9}}),
                  ev("IssuesEvent", {"action": "opened", "issue": {"number": 12, "title": "new"}}),
                  ev("PullRequestEvent", {"action": "merged", "number": 7, "pull_request": {"number": 7}})]
        have, missing = updates.compare(events, rows, now)
        self.assertEqual([k for k, _ in missing], ["issue:12:opened"])
        r = updates.backfill_row(missing[0][1], "https://github.com/o/r")
        body = notion_activity.notion_body("db", r)
        props = {k: ({"title": [{"plain_text": v["title"][0]["text"]["content"]}]} if "title" in v else v) for k, v in body["properties"].items()}
        self.assertEqual(updates.notion_key({"properties": props}), "issue:12:opened")
        late = dict(events[-1], created_at="2026-12-19T11:59:00Z")
        self.assertEqual(updates.compare([late], [], now)[1], [])


if __name__ == "__main__":
    unittest.main()
