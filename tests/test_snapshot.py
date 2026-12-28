import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from tools import refresh_single as m


class Snapshot(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.home = Path(temp.name).resolve()
        self.folder = self.home / ".my-dev-skills"
        self.folder.mkdir()
        self.pref = self.folder / "preferences.json"
        self.cfg = dict(mode="single", members=[dict(provider="codex", model="trial-model", effort="low")],
                        level="auto", parallel=False)
        self.pref.write_text(json.dumps(self.cfg))
        env = patch.dict(os.environ, MY_DEV_SKILLS_HOME=str(self.folder), HOME=str(self.home),
                         USERPROFILE=str(self.home))
        env.start()
        self.addCleanup(env.stop)

    def build(self):
        return m.local_build(self.home/"private", "portable", self.home, False, snapshot_preview=True)

    def test_private_and_drift(self):
        import re
        root = self.build()
        entry = (root/"SKILL.md").read_text("utf8")
        self.assertEqual(entry.count("일회 선택은 별도 대상 검증"), 1)
        self.assertIn("trial-model", entry)
        if os.name == "nt":
            self.assertIn(f"& '{Path(sys.executable).resolve()}' -X utf8 -B", entry)
            self.assertNotIn("py -3", entry)
            smoke = subprocess.run([sys.executable, "-X", "utf8", "-B",
                                    root/"scripts/council.py", "--help"], capture_output=True)
            self.assertEqual(smoke.returncode, 0, smoke.stderr)
            self.assertNotIn(sys.executable, (m.build(self.home/"default", host="portable")/"SKILL.md").read_text("utf8"))
        self.assertNotIn(str(self.home), entry)
        self.assertIn("활성 미확인", entry)
        self.assertNotIn("trial-model", (m.build(self.home/"public", host="portable")/"SKILL.md").read_text("utf8"))
        pin = re.search(r"--expect-preview ([a-f0-9]{64})", entry)[1]
        def verify():
            return subprocess.run([sys.executable, "-B", "-X", "utf8", root/"scripts/settings.py",
                                   "show", "--expect-preview", pin], capture_output=True)
        verified = verify()
        self.assertEqual(verified.returncode, 0)
        self.assertEqual(json.loads(verified.stdout), self.cfg)
        for raw in ("", "~/.my-dev-skills", str(self.folder) + os.sep):
            with patch.dict(os.environ, MY_DEV_SKILLS_HOME=raw):
                self.assertEqual(verify().returncode, 0)
        with patch.dict(os.environ, MY_DEV_SKILLS_HOME="relative"):
            self.assertNotEqual(verify().returncode, 0)
        self.assertIn("BypassSandbox·권한 상승·재시도", entry)
        self.assertNotIn("`settings.py show` 검증 필수", entry)
        self.assertNotIn("호스트 시스템 메시지", entry)
        self.assertIn("도구·명령·파일조회·위임 없이", entry)
        original = self.pref.read_bytes()
        for bad in (original.replace(b'{', b'{"level":"auto",', 1), original + b" " * 16385):
            self.pref.write_bytes(bad)
            self.assertNotEqual(verify().returncode, 0)
        self.pref.write_bytes(original)
        link = self.home/"duplicate"
        link.hardlink_to(self.pref)
        self.assertNotEqual(verify().returncode, 0)
        link.unlink()
        good = pin
        pin = ""
        self.assertNotEqual(verify().returncode, 0)
        pin = good
        other = self.home/"other"
        other.mkdir()
        (other/"preferences.json").write_bytes(self.pref.read_bytes())
        with patch.dict(os.environ, MY_DEV_SKILLS_HOME=str(other)):
            self.assertIn(b"Preview mismatch", verify().stderr)
        self.pref.write_text(json.dumps(dict(self.cfg, level="strict")))
        self.assertNotEqual(verify().returncode, 0)
        self.pref.unlink()
        self.assertNotEqual(verify().returncode, 0)

    def test_invalid(self):
        for host, bind, hook in [("codex", False, False), ("portable", True, False), ("portable", False, True)]:
            with self.assertRaises(ValueError):
                m.validate_preview(host, bind, hook, True)
        self.pref.write_text(json.dumps(dict(self.cfg, secret="never")))
        with self.assertRaises(ValueError):
            self.build()

    def test_hook_conflict(self):
        config = self.home/".gemini/config"
        config.mkdir(parents=True)
        (config/"hooks.json").write_text("{}")
        with self.assertRaisesRegex(ValueError, "existing Antigravity"):
            m.refresh(self.home, "portable", "old", apply=True, snapshot_preview=True)
        self.assertEqual((config/"hooks.json").read_text(), "{}")

    def test_refresh_cli(self):
        root = m.build(self.home/m.ROOTS["portable"], host="portable")
        pin = m.check(root)
        def cli(host, *args):
            return subprocess.run([sys.executable, "-X", "utf8", "-B", m.__file__, host,
                                   "--expect", pin, "--snapshot-preview", *args], capture_output=True)
        for host, opts in [("codex", []), ("portable", ["--bind-preview"]),
                           ("portable", ["--prompt", "x"]), ("portable", ["--hook-preview"])]:
            result = cli(host, *opts)
            self.assertEqual(result.returncode, 2)
            self.assertIn(b"--snapshot-preview requires", result.stderr)
        plan = cli("portable")
        self.assertEqual(plan.returncode, 0, plan.stderr)
        self.assertEqual(m.check(root), pin)
        applied = cli("portable", "--apply")
        self.assertEqual(applied.returncode, 0, applied.stderr)
        self.assertNotEqual(pin, m.check(root))
        self.assertIn(m.check(root).encode(), plan.stdout)

    @unittest.skipUnless(os.name == "nt", "Windows launcher")
    def test_launcher_paths(self):
        self.assertIn("(x86)", m.windows_launcher(Path("C:/Program Files (x86)/python.exe")))
        for folder in ["WindowsApps", "bad'quote", "bad`code", "bad$var"]:
            with self.assertRaises(ValueError):
                m.windows_launcher(Path("C:/Tools")/folder/"python.exe")
