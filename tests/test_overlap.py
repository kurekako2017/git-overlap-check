import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

CLI = Path(__file__).resolve().parents[1] / "git_overlap_check.py"


class CLIIntegration(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.repo = Path(temp.name)
        self.git("init", "-q", "-b", "main")
        self.git("config", "user.email", "fixture@example.invalid")
        self.git("config", "user.name", "Test Fixture")
        self.git("config", "core.autocrlf", "false")
        self.put("tracked.txt", "base")
        self.put(".gitignore", "cache/\n")
        self.git("add", ".")
        self.git("commit", "-qm", "base")
        self.git("switch", "-qc", "incoming")
        self.put("tracked.txt", "incoming")
        self.put("dir", "replacement")
        self.put("cache/release.txt", "incoming")
        self.git("add", "tracked.txt", "dir")
        self.git("add", "-f", "cache/release.txt")
        self.git("commit", "-qm", "incoming")
        self.git("switch", "-q", "main")

    def put(self, name, text):
        f = self.repo / name
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text(text, encoding="utf-8")

    def git(self, *args):
        return subprocess.check_output(["git", "-C", self.repo, *args])

    def check_cli(self, target="incoming"):
        return subprocess.run([sys.executable, str(CLI), "-C", str(self.repo),
                               "--json", "--", target], capture_output=True, text=True)

    def test_unrelated_and_read_only(self):
        self.put("other.txt", "local")
        before = (self.repo / ".git" / "index").read_bytes()
        refs = self.git("show-ref")
        p = self.check_cli()
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertEqual(json.loads(p.stdout)["overlaps"], [])
        self.assertEqual(before, (self.repo / ".git" / "index").read_bytes())
        self.assertEqual(refs, self.git("show-ref"))

    def test_local_collision_kinds(self):
        self.put("tracked.txt", "staged")
        self.git("add", "tracked.txt")
        self.put("tracked.txt", "unstaged")
        self.put("dir/my note.txt", "untracked")
        self.put("cache/release.txt", "ignored")
        p = self.check_cli()
        self.assertEqual(p.returncode, 1, p.stderr)
        hits = {x["path"]: x["kinds"] for x in json.loads(p.stdout)["overlaps"]}
        self.assertEqual(hits["tracked.txt"], ["unstaged", "staged"])
        self.assertEqual(hits["dir/my note.txt"], ["untracked"])
        self.assertEqual(hits["cache"], ["ignored"])

    def test_invalid_target_fails_closed(self):
        p = self.check_cli("--help")
        self.assertEqual(p.returncode, 2)
        self.assertEqual(p.stdout, "")


if __name__ == "__main__":
    unittest.main()
