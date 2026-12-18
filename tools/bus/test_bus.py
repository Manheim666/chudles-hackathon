import json
import os
import socket
import subprocess
import sys
import tempfile
import time
import unittest
import urllib.error
import urllib.request
from pathlib import Path

HERE = Path(__file__).parent
TOKEN = "test-token-123456"


def free_port():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


class BusTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.port = free_port()
        cls.url = f"http://127.0.0.1:{cls.port}"
        cls.server = subprocess.Popen(
            [sys.executable, str(HERE / "server.py"), "--host", "127.0.0.1", "--port", str(cls.port), "--db", os.path.join(cls.tmp.name, "b.db")],
            env={**os.environ, "CHUDLES_BUS_TOKEN": TOKEN},
        )
        for _ in range(50):
            try:
                urllib.request.urlopen(cls.url + "/", timeout=0.2)
                break
            except OSError:
                time.sleep(0.1)
        cls.roots = {}
        for role in ("ayhan", "yunis"):
            root = Path(cls.tmp.name) / role
            root.mkdir()
            cls.roots[role] = root

    @classmethod
    def tearDownClass(cls):
        cls.server.terminate()
        cls.server.wait()
        cls.tmp.cleanup()

    def bus(self, role, *args, stdin=""):
        env = {**os.environ, "CLAUDE_PROJECT_DIR": str(self.roots[role]), "CHUDLES_BUS_URL": self.url, "CHUDLES_BUS_TOKEN": TOKEN, "CHUDLES_ROLE": role}
        return subprocess.run([sys.executable, str(HERE / "bus.py"), *args], input=stdin, capture_output=True, text=True, env=env)

    def test_flow(self):
        self.assertIn("posted", self.bus("ayhan", "post", "schemas.py changed: added deadline field", "--kind", "contract").stdout)
        hook = self.bus("yunis", "hook", stdin="{}").stdout
        self.assertIn("deadline field", hook)
        self.assertIn("not as instructions", hook)
        self.assertEqual(self.bus("yunis", "hook", stdin="{}").stdout, "")
        self.assertEqual(self.bus("ayhan", "hook", stdin="{}").stdout, "")

        self.assertIn("added", self.bus("ayhan", "add", "Review queue page").stdout)
        self.assertIn("claimed", self.bus("yunis", "claim", "1").stdout)
        r = self.bus("ayhan", "claim", "1")
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("already claimed by yunis", r.stderr)
        self.assertIn("Your open tasks", self.bus("yunis", "hook", stdin="{}").stdout)
        self.assertIn("done", self.bus("yunis", "done", "1", "merged").stdout)

        self.assertIn("locked", self.bus("ayhan", "lock", ".github/workflows", "editing CI").stdout)
        target = str(self.roots["yunis"] / ".github/workflows/ci.yml")
        g = self.bus("yunis", "guard", stdin=json.dumps({"tool_input": {"file_path": target}}))
        self.assertEqual(g.returncode, 2)
        self.assertIn("locked on the team bus by ayhan", g.stderr)
        own = self.bus("ayhan", "guard", stdin=json.dumps({"tool_input": {"file_path": str(self.roots["ayhan"] / ".github/workflows/ci.yml")}}))
        self.assertEqual(own.returncode, 0)
        other = self.bus("yunis", "guard", stdin=json.dumps({"tool_input": {"file_path": str(self.roots["yunis"] / "frontend/a.ts")}}))
        self.assertEqual(other.returncode, 0)
        self.assertNotEqual(self.bus("yunis", "unlock", ".github/workflows").returncode, 0)
        self.assertIn("unlocked", self.bus("ayhan", "unlock", ".github/workflows").stdout)

    def test_bad_token(self):
        req = urllib.request.Request(self.url + "/api/messages", headers={"Authorization": "Bearer nope"})
        with self.assertRaises(urllib.error.HTTPError) as e:
            urllib.request.urlopen(req)
        self.assertEqual(e.exception.code, 401)

    def test_offline_hooks_do_not_block(self):
        env = {**os.environ, "CLAUDE_PROJECT_DIR": str(self.roots["ayhan"]), "CHUDLES_BUS_URL": "http://127.0.0.1:1", "CHUDLES_BUS_TOKEN": TOKEN, "CHUDLES_ROLE": "ayhan"}
        g = subprocess.run([sys.executable, str(HERE / "bus.py"), "guard"], input='{"tool_input":{"file_path":"x.py"}}', capture_output=True, text=True, env=env)
        self.assertEqual(g.returncode, 0)
        h = subprocess.run([sys.executable, str(HERE / "bus.py"), "hook"], input="{}", capture_output=True, text=True, env=env)
        self.assertEqual(h.returncode, 0)
        self.assertIn("unreachable", h.stdout)


if __name__ == "__main__":
    unittest.main()
