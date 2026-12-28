import contextlib
import io
import json
from pathlib import Path
import shutil
import subprocess
import sys
import unittest
from unittest.mock import patch

import test_council as fixtures
from test_council import council


class RuntimeTests(unittest.TestCase):
    setUp = fixtures.CouncilTests.setUp
    prepare = fixtures.CouncilTests.prepare
    record = fixtures.CouncilTests.record
    first = fixtures.CouncilTests.first
    review = fixtures.CouncilTests.review

    def diff(self, name="doc.md", change="update"):
        path = self.args.out.parent / "diff"
        path.write_text(f"--- a/{name}\n+++ b/{name}\n@@ -0,0 +1 @@\n+{change}\n", encoding="utf8")
        return path

    def invoke(self, *args):
        with patch("sys.argv", ["council", *map(str, args)]), contextlib.redirect_stdout(io.StringIO()) as out:
            rc = council.main()
        return rc, json.loads(out.getvalue())

    def test_decision_risk(self):
        for change in ["score >= 0.8", "THRESHOLD = 0.75", "PLC output", "interlock"]:
            rc, info = self.invoke("triage", "--diff", self.diff("logic.py", change))
            self.assertEqual((rc, info["level"]), (0, "strict"))
            self.assertIn("decision", info["reasons"])

    def test_display_change_scope(self):
        path = self.diff()
        patch_text = ("diff --git a/view.html b/view.html\nindex 123..456 100644\n"
                      "--- a/view.html\n+++ b/view.html\n@@ -1,3 +1,3 @@\n <body>\n"
                      "-<h1>Welcom</h1>\n+<h1>Welcome</h1>\n </body>\n")
        path.write_text(patch_text, encoding="utf8")
        self.assertEqual(council.runtime.triage(path)["level"], "strict")
        css = (patch_text.replace("view.html", "style.css").replace("<body>", ".card {")
               .replace("</body>", "}").replace("<h1>Welcom</h1>", "padding: 4px;")
               .replace("<h1>Welcome</h1>", "padding: 8px;"))
        for patch, level in [
            (css, "light"), (css.replace("8px", "9px"), "standard"),
            (css.replace("style.css", "style.CSS"), "light"),
            (css.replace("8px", "0px"), "standard"),
            (css.replace("4px", "0px").replace("8px", "4px"), "standard"),
            (css.replace("8px", "4px"), "standard"),
            (css.replace("8px", "3px").replace("\n", "\r\n"), "light"),
            (css.replace("8px", "8px 6px"), "standard"),
            (css.replace("padding", "margin"), "standard"),
            (css.replace("style.css", "auth.css"), "strict"),
            (css + "@@ -6 +6 @@\n-x\n+y\n", "standard"),
            (css + "--- a/auth.py\n+++ b/auth.py\n@@ -1 +1 @@\n-a\n+b\n", "strict"),
            (css.replace("1,3", "1,4"), "strict"),
        ]:
            path.write_bytes(patch.encode("utf8"))
            self.assertEqual(council.runtime.triage(path)["level"], level, patch)

    def test_document_reason_boundary(self):
        path = self.diff()
        for count, level, reason in [(50, "light", "documentation"), (51, "standard", "ordinary")]:
            path.write_text(f"--- a/notes.md\n+++ b/notes.md\n@@ -0,0 +1,{count} @@\n"
                            + "+note\n" * count, encoding="utf8")
            result = council.runtime.triage(path)
            self.assertEqual((result["level"], result["reasons"]), (level, [reason]))

    def test_triage(self):
        for name, expected in [("doc.md", "light"), ("x.py", "standard"),
                               ("auth.py", "strict"), ("schema.sql", "strict"),
                               (".github/workflows/x.yml", "strict")]:
            rc, info = self.invoke("triage", "--diff", self.diff(name))
            self.assertEqual((rc, info["level"]), (0, expected))
        self.assertEqual(council.runtime.triage(self.diff(change="secret"))["level"], "strict")
        empty = self.args.packet.with_name("empty")
        empty.touch()
        with self.assertRaises(ValueError):
            council.runtime.triage(empty)

    def test_levels_and_stale_diff(self):
        self.args.level = "light"
        self.args.diff = self.diff("login.py")
        self.first()
        self.assertEqual(council.run_status(self.args.run_dir)["state"], "RECHECK_REQUIRED")
        self.diff()
        with self.assertRaises(ValueError):
            council.recheck(self.args)
        self.config["level"] = "strict"
        self.assertEqual(council.review_scope(self.config, self.args)[0], "strict")

    def test_t3_floor_and_resume(self):
        self.args.diff = self.diff("auth.py")
        self.assertEqual(len(self.prepare("light")["seats"]), 3)
        self.record(0)
        folder = self.args.run_dir
        self.assertEqual(self.invoke("resume", "--run-dir", folder)[1]["missing_seats"], [1, 2])
        self.record(1)
        self.assertEqual(self.record(2), 3)
        self.assertEqual(council.run_status(folder)["next"], "t3-recheck-prepare")
        (folder / "main.json").write_bytes(b"{}")
        with self.assertRaises(ValueError):
            council.run_status(folder)

    def test_cli_status(self):
        self.first()
        council.recheck(self.args)
        self.assertEqual(council.run_status(self.args.run_dir)["state"], "PASS")
        (self.args.run_dir / "round2" / "packet.txt").write_bytes(b"tamper")
        with self.assertRaises(ValueError):
            council.run_status(self.args.run_dir)

    def test_audit_is_locked_and_required(self):
        self.prepare("light")
        folder = self.args.run_dir
        append = council.append_record

        def intercept(path, entry):
            if path.name == "attempts.jsonl":
                self.assertTrue((folder.parent.parent / "t3-threads.lock").exists())
                self.assertFalse((folder / "round1.json").exists())
                raise OSError("disk full")
            append(path, entry)

        with patch.object(council, "append_record", intercept), self.assertRaises(OSError):
            self.record(0)
        self.assertFalse((folder / "round1.json").exists())
        self.assertEqual(council.run_status(folder)["state"], "INCOMPLETE")

    def test_active_lock_not_stolen(self):
        lock = self.args.out.parent / "t3-threads.lock"
        owner = council.acquire_lock(lock)
        try:
            with self.assertRaises(TimeoutError):
                council.acquire_lock(lock, timeout=0.05, stale_after=-1)
        finally:
            council.release_lock(lock, owner)

    def test_verification(self):
        diff = self.diff()
        script = "import sys,pathlib;print(sys.argv[1]);pathlib.Path('diff').write_bytes(b'x')"
        rc, info = self.invoke("verify-run", "--diff", diff, "--cwd", diff.parent, "--",
                               sys.executable, "-c", script, "a & b")
        folder = Path(info["run_dir"])
        self.assertEqual(rc, 0)
        self.assertTrue(info["changed"])
        self.assertIsNone(info["usage"])
        self.assertGreaterEqual(info["duration_seconds"], 0)
        self.assertEqual((folder / "stdout.bin").read_bytes().strip(), b"a & b")
        self.assertEqual(council.run_status(folder)["state"], "VERIFICATION_PASSED")
        (folder / "stderr.bin").write_bytes(b"x")
        with self.assertRaises(ValueError):
            council.run_status(folder)

    def test_verification_errors(self):
        with self.assertRaises(ValueError):
            self.invoke("verify-run", "program")
        for cmd, status in [([sys.executable, "-c", "raise SystemExit(5)"], "failed"),
                            ([sys.executable, "-c", "import time;time.sleep(10)"], "timeout"),
                            (["no-such-executable-abc123"], "error")]:
            rc, info = self.invoke("verify-run", "--timeout", "1", "--cwd", self.args.out.parent, "--", *cmd)
            self.assertNotEqual(rc, 0)
            self.assertEqual(info["status"], status)
            self.assertIsNone(info["changed"])
            self.assertEqual(info["exit_code"], 5 if status == "failed" else None)

    @unittest.skipUnless(shutil.which("git"), "requires Git")
    def test_git_snapshot(self):
        root = self.args.out.parent / "repo"
        root.mkdir()

        def git(*args):
            subprocess.run(["git", *args], cwd=root, check=True, capture_output=True)

        git("init")
        tracked = root / "file"
        tracked.write_bytes(b"base")
        git("add", "file")
        git("-c", "user.name=Test", "-c", "user.email=test@example.invalid",
            "-c", "commit.gpgsign=false", "commit", "-m", "init")
        before = council.runtime.fingerprint(root, None)
        tracked.write_bytes(b"dirty")
        dirty = council.runtime.fingerprint(root, None)
        self.assertNotEqual(before, dirty)
        (root / "new").write_bytes(b"new")
        self.assertNotEqual(dirty, council.runtime.fingerprint(root, None))
        rc, info = self.invoke("verify-run", "--cwd", root, "--out", root / "runs",
                               "--", sys.executable, "-c", "pass")
        self.assertEqual(rc, 0)
        self.assertIs(info["changed"], False)

    def test_prepared(self):
        self.args.command = "prepare"
        self.args.diff = self.diff()
        self.args.level = None
        council.round_one(self.args)
        status = council.run_status(next(self.args.out.iterdir()))
        self.assertEqual((status["state"], status["level"]), ("PREPARED", "light"))

    def test_audit_failure_stops_future_seats(self):
        self.prepare("standard")
        with patch.object(council, "append_record", side_effect=OSError("full")), self.assertRaises(OSError):
            self.record(0)
        with self.assertRaises(FileExistsError):
            self.record(1)
        self.assertFalse((self.args.run_dir / "round1.json").exists())
