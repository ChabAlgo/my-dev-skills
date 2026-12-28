import json
import re
import shutil
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
from argparse import Namespace

ROOT = Path(__file__).resolve().parents[1]
D = ROOT / "skills/dev-council/scripts"
sys.path.insert(0, str(D))
import council
import plan_check


class UnifiedTests(unittest.TestCase):
    def setUp(self):
        self.base = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.repo = self.base / "한글 project"
        self.repo.mkdir()

    def test_risk(self):
        path = self.base / "diff"
        for name, old, new, level in [
            ("README.md", "author Jane", "author Jo", "light"),
            ("logic.py", "x < n", "x <= n", "strict"),
            ("logic.py", "if x > 1: stop()", "", "strict"),
            ("SKILL.md", "ask", "overwrite", "strict"),
            ("AGENTS.md", "ask", "overwrite", "strict"),
            ("app.py", "limit = 9", "limit = 10", "strict")
        ]:
            path.write_text(f"--- a/{name}\n+++ b/{name}\n@@ -1,2 +1,2 @@\n-{old}\n+{new}\n login\n")
            self.assertEqual(council.runtime.triage(path)["level"], level)
        path.write_text("--- a/README.md\n+++ b/README.md\n+author\n--- a/logic.py\n+++ b/logic.py\n-x > 1\n")
        self.assertEqual(council.runtime.triage(path)["level"], "strict")
        args = Namespace(stage="build-verify", level="light")
        cfg = dict(mode="single", level="auto", members=[{}])
        self.assertEqual(council.review_scope(cfg, args)[0], "strict")
        args.confirmed_lower = True
        self.assertEqual(council.review_scope(cfg, args)[0], "light")

    def run_test(self, body):
        (self.repo / "test_one.py").write_text("import unittest\n" + body)
        spec = self.base / "plan.json"
        spec.write_text(json.dumps({"criteria":{"R":{"expect":"yes","forbid":"no"}}}))
        out = subprocess.run([sys.executable, "-X", "utf8", "-B", str(D / "council.py"), "verify-run",
                                       "--out", str(self.base / "runs"), "--plan", str(spec), "--requirement", "R", "--",
                                       sys.executable, "-B", "-m", "unittest"], cwd=self.repo, stdout=subprocess.PIPE)
        return Path(json.loads(out.stdout)["run_dir"])

    def test_acceptance(self):
        def git(*args):
            subprocess.run(["git", "-c", "user.email=test@example.org", "-c", "user.name=Test", *args],
                           cwd=self.repo, check=True, capture_output=True)
        git("init")
        git("commit", "--allow-empty", "-m", "base")
        row = dict(id="work", after=[], state="done", files=["a"], covers=["R"], evidence="missing")
        plan = dict(tasks=[row], required=["R"], criteria={"R":dict(expect="yes", forbid="no")})

        def check():
            return plan_check.analyze(plan, self.repo)["ready_for_acceptance"]

        self.assertFalse(check())
        for body in ("", "class T(unittest.TestCase):\n def test_a(self): self.skipTest('skip')"):
            row["evidence"] = str(self.run_test(body))
            self.assertFalse(check())
        folder = self.run_test("class T(unittest.TestCase):\n def test_a(self): pass")
        row["evidence"] = str(folder)
        self.assertTrue(check())
        other = dict(row, id="other", files=["b"])
        shared = dict(plan, tasks=[row, other])
        with patch.object(council.runtime, "snapshot", wraps=council.runtime.snapshot) as snapshot:
            self.assertTrue(plan_check.analyze(shared, self.repo)["ready_for_acceptance"])
            self.assertEqual(snapshot.call_count, 1)
            changed = self.repo / "extra.txt"
            changed.write_text("new")
            self.assertEqual(set(plan_check.analyze(shared, self.repo)["evidence"].values()), {"stale"})
            self.assertEqual(snapshot.call_count, 2)
            changed.unlink()
        other["covers"] = ["S"]
        mixed = dict(shared, required=["R", "S"], criteria=dict(plan["criteria"], S=plan["criteria"]["R"]))
        result = plan_check.analyze(mixed, self.repo)
        self.assertEqual(result["evidence"], {"work": "current", "other": "unbound"})
        self.assertFalse(result["ready_for_acceptance"])
        other["covers"] = []
        separate = self.base / "separate"
        shutil.copytree(folder, separate)
        other["evidence"] = str(separate)
        with patch.object(council.runtime, "snapshot", wraps=council.runtime.snapshot) as snapshot:
            self.assertTrue(plan_check.analyze(shared, self.repo)["ready_for_acceptance"])
            self.assertEqual(snapshot.call_count, 2)
        other["evidence"] = "missing"
        self.assertFalse(plan_check.analyze(shared, self.repo)["ready_for_acceptance"])
        self.assertEqual(council.runtime.current_evidence(folder, self.repo, ["other"]), "unbound")
        plan["criteria"]["R"]["expect"] = "changed"
        self.assertFalse(check())
        plan["criteria"]["R"]["expect"] = "yes"
        change = self.repo / "new.cfg"
        def resume():
            cmd = [sys.executable, "-B", str(D / "council.py"), "resume", "--run-dir", str(folder)]
            return json.loads(subprocess.check_output(cmd, cwd=self.repo))["state"]

        self.assertEqual(resume(), "VERIFICATION_PASSED")
        change.touch()
        for _ in range(2):
            self.assertEqual(resume(), "REVERIFY")
        self.assertFalse(check())
        change.unlink()
        self.assertTrue(check())
        (folder / "stdout.bin").write_bytes(b"edited")
        self.assertFalse(check())
        (folder / "verification.json").unlink()
        self.assertFalse(check())

    def test_inspect(self):
        (self.repo / "screen.xaml").touch()
        (self.repo / "node_modules").mkdir()
        (self.repo / "node_modules/app.py").touch()
        self.assertEqual(council.runtime.inspect_project(self.repo)["signals"], {"desktop": "screen.xaml"})
        self.assertTrue(council.runtime.inspect_project(self.repo, 1)["truncated"])

    def test_entry_profiles(self):
        import hashlib
        sys.path.insert(0, str(ROOT / "tools"))
        from build_single import build
        from install import SKILLS
        for host in ("portable", "claude", "codex"):
            out = build(self.repo / host, host=host)
            self.assertEqual(list(out.rglob("SKILL.md")), [out/"SKILL.md"])
            self.assertEqual({p.parent.name for p in out.glob("modules/*/guide.md")},
                             set(SKILLS) - {"dev-council"})
            entry = (out/"SKILL.md").read_text("utf8")
            self.assertEqual("disable-model-invocation: true" in entry.split("---")[1], host == "claude")
            policy = out/"agents/openai.yaml"
            self.assertEqual(policy.exists(), host == "codex")
            if policy.exists():
                self.assertEqual(policy.read_text("utf8"), "policy:\n  allow_implicit_invocation: false\n")
            hashes = {p.relative_to(out).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
                      for p in out.rglob("*") if p.is_file() and p != out/"manifest.json"}
            self.assertEqual(json.loads((out/"manifest.json").read_bytes()), hashes)
            keys = [line.split(":", 1)[0] for line in entry.split("---")[1].splitlines() if line.strip()]
            self.assertEqual(len(keys), len(set(keys)))
            if host == "codex":
                with self.assertRaises(FileExistsError):
                    build(self.repo / host, host="claude")
                self.assertEqual(entry, (out/"SKILL.md").read_text("utf8"))
                self.assertTrue(policy.exists())
            self.assertIn("references/start-gate.md", entry)
            self.assertIn("동작 불변", entry)
            self.assertIn("claimed_seats", (out/"references/workflow.md").read_text("utf8"))
        default = self.repo / "default"
        subprocess.run([sys.executable, "-B", str(ROOT/"tools/build_single.py"), str(default)],
                       check=True, capture_output=True)
        self.assertEqual((default/"dev-council/manifest.json").read_bytes(),
                         (self.repo/"portable/dev-council/manifest.json").read_bytes())
        section = (ROOT/"README.md").read_text("utf8").split("## 가볍게 사용하기")[1].split("## 빠른 설치")[0]
        for example in ("Codex · `$dev-council", "Claude Code · `/dev-council"):
            self.assertIn(example, section)
        with self.assertRaises(ValueError):
            build(self.repo/"other", host="unknown")

    def test_single(self):
        sys.path.insert(0, str(ROOT / "tools"))
        from build_single import build
        out = build(self.repo)
        self.assertEqual(len(list(out.rglob("SKILL.md"))), 1)
        self.assertEqual(len(list(out.glob("modules/*/guide.md"))), 6)
        self.assertEqual((out/"VERSION").read_bytes(), (ROOT/"VERSION").read_bytes())
        for doc in out.rglob("*.md"):
            content = doc.read_text("utf8")
            self.assertNotRegex(content, r"(?<![\w.-])skills/[a-z-]+")
            for link in re.findall(r"\]\(([^)#]+)\)", content):
                if "://" not in link:
                    self.assertTrue((doc.parent / link).is_file(), (doc, link))
        entry = (out / "SKILL.md").read_text("utf8")
        for guide in out.glob("modules/*/guide.md"):
            self.assertIn(guide.relative_to(out).as_posix(), entry)
        subprocess.run([sys.executable, "-X", "utf8", "-B", str(out/"scripts/council.py"), "self-test"],
                       check=True, capture_output=True, cwd=self.repo)
        with self.assertRaises(FileExistsError):
            build(self.repo)
        subprocess.run([sys.executable, "-B", str(out/"scripts/council.py"), "inspect"],
                       cwd=self.repo, check=True, capture_output=True)

    def test_budget(self):
        task = dict(id="a", after=[], state="pending", covers=["a"], files=["a"])
        plan = dict(required=["a"], tasks=[task], limits={"calls":2, "tokens":100},
                    history=[dict(calls=1, failure="same"), dict(calls=1, failure="same", effect="unknown")])
        result = plan_check.analyze(plan)
        self.assertIsNone(result["usage"]["tokens"])
        self.assertEqual(result["ready"], [])
        self.assertEqual(set(result["pause"]), {"calls","tokens","change-strategy","reconcile-effect"})
        self.assertEqual(plan_check.analyze(dict(required=["a"], tasks=[task]))["ready"], ["a"])

    def test_multi_file_risks(self):
        path = self.base / "mixed.diff"
        def patch(name, a, b):
            return f"--- a/{name}\n+++ b/{name}\n@@ -1 +1 @@\n-{a}\n+{b}\n"
        prefix = patch("README.md", "> if x", "> if y")
        path.write_text(prefix)
        self.assertEqual(council.runtime.triage(path)["level"], "light")
        for name, a, b, expected in [
            ("AGENTS.md", "ask", "overwrite", "strict"),
            ("modules/a/guide.md", "ask", "overwrite", "strict"),
            ("app.py", "check_auth(user)", "pass", "strict"),
            ("app.py", "a and b", "a or b", "strict"),
            ("main.c", "#if MODE", "#if DEBUG", "strict"),
            ("app.py", "x = foo()", "x = bar()", "standard"),
            ("app.py", "-- bar", "++ foo", "standard"),
        ]:
            path.write_text(prefix + patch(name, a, b))
            info = council.runtime.triage(path)
            self.assertEqual((info["files"], info["level"]), (2, expected), name)
        path.write_text(prefix.replace("-1 +1", "-1,2 +1"))
        self.assertIn("invalid-hunk", council.runtime.triage(path)["reasons"])

    def test_approval_and_legacy(self):
        cfg = dict(mode="single", level="light", members=[{}])
        args = Namespace(stage="build-verify", level=None, confirmed_lower=True)
        with self.assertRaises(ValueError):
            council.review_scope(cfg, args)
        args.confirmed_lower = False
        self.assertEqual(council.review_scope(cfg, args)[0], "strict")
        task = dict(id="x", after=[], covers=["a"], files=["a"], state="done", evidence="old.log")
        plan = dict(required=["a"], tasks=[task])
        self.assertFalse(plan_check.analyze(plan, self.repo)["ready_for_acceptance"])
        for bad in ([], {"a": None}):
            with self.assertRaises(ValueError):
                plan_check.analyze(dict(plan, criteria=bad))

    def test_build_conditions(self):
        path = self.base / "build.diff"
        for directive in ("if", "ifdef", "ifndef", "elif", "elifdef", "elifndef",
                          "else", "endif", "define", "undef"):
            for ext in ("h", "c", "cpp", "cs"):
                path.write_text(f"--- a/a.{ext}\n+++ b/a.{ext}\n@@ -1 +1 @@\n"
                                f"-#{directive} PROD\n+ # {directive} DEBUG\n")
                self.assertEqual(council.runtime.triage(path)["level"], "strict")
        path.write_text("--- a/CMakeLists.txt\n+++ b/CMakeLists.txt\n@@ -1 +1 @@\n"
                        "-if(ENABLE_TLS)\n+if(NOT ENABLE_TLS)\n")
        self.assertIn("delivery", council.runtime.triage(path)["reasons"])

    def test_nested_references(self):
        sys.path.insert(0, str(ROOT / "tools"))
        from build_single import resolve_references
        files = {"SKILL.md": b"skills/dev-council/scripts/council.py",
                 "scripts/council.py": b"",
                 "modules/build-verify/guide.md": b"skills/dev-council/SKILL.md"}
        resolve_references(files)
        self.assertEqual(files["SKILL.md"], b"scripts/council.py")
        self.assertEqual(files["modules/build-verify/guide.md"], b"../../SKILL.md")
        with self.assertRaises(ValueError):
            resolve_references({"SKILL.md": b"skills/dev-council/missing.py"})
