import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import notion_activity
import updates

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
        r = notion_activity.row("issues", {"sender": {"login": "hajizadaa"}, "action": "labeled", "label": {"name": "status:blocked"},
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


if __name__ == "__main__":
    unittest.main()
