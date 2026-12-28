import hashlib
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from tools.build_single import build


class Refresh(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name)

    def test_entry(self):
        for host in ("portable", "codex", "claude"):
            root = build(self.home/host, host=host)
            entry = (root/"SKILL.md").read_text("utf8")
            for text in ("저장값 사용 / 단일 모델 / 모델 변경", "보통 1~3개", "전체 탐색", "식별자",
                         "MY_DEV_SKILLS_HOME", "preferences.json", "미관측", "1회",
                         "저장값 적용", "settings.py show", "위임", "재시도"):
                self.assertIn(text, entry.split("### 2.")[0])
            self.assertLess(len(entry.encode()), 7500)

    def test_update(self):
        from tools import refresh_single as m
        old = build(self.home/".agents/skills", host="codex")
        pin = m.check(old)
        def update():
            return m.refresh(self.home, "codex", pin, apply=True)
        self.assertIsNone(update())
        with self.assertRaises(ValueError):
            m.refresh(self.home, "codex", "0"*64, apply=True)
        original = old/"VERSION"
        original.write_text("edited")
        with self.assertRaises(ValueError):
            update()
        self.assertEqual(original.read_text(), "edited")

    def test_restore(self):
        from tools import refresh_single as m
        old = build(self.home/".claude/skills", host="claude")
        pin = m.check(old)
        def update():
            return m.refresh(self.home, "claude", pin, apply=True)
        def changed(parent, host):
            new = build(parent, host=host)
            import json
            manifest = new/"manifest.json"
            hashes = json.loads(manifest.read_bytes())
            (new/"VERSION").write_bytes(b"new")
            hashes["VERSION"] = hashlib.sha256(b"new").hexdigest()
            manifest.write_text(json.dumps(hashes))
            return new
        with patch.object(m, "build", changed):
            real = m.activate
            def fail_once(src, dst):
                if src.name == "dev-council":
                    raise PermissionError
                real(src, dst)
            with patch.object(m, "activate", fail_once), patch(
                    "builtins.print", side_effect=[None, BrokenPipeError()]):
                with self.assertRaises(PermissionError):
                    update()
            self.assertEqual(m.check(old), pin)
            backup = update()
            self.assertEqual(m.check(backup), pin)
            self.assertEqual((old/"VERSION").read_bytes(), b"new")

    def test_guardrails(self):
        from tools import refresh_single as m
        root = build(self.home/".agents/skills", host="codex")
        pin = m.check(root)
        cmd = m.prompt(self.home, pin, "설계")
        self.assertIn(str(root/"SKILL.md"), cmd)
        self.assertIn("설계", cmd)
        work = self.home/".agents/dev-council-updates"
        (work/"active").mkdir(parents=True)
        with self.assertRaises(FileExistsError):
            m.refresh(self.home, "codex", pin, apply=True)
        (work/"active").rmdir()
        def changed(parent, host):
            result = build(parent, host=host)
            (root/"VERSION").write_bytes(b"edit")
            return result
        with patch.object(m, "build", changed), self.assertRaises(ValueError):
            m.refresh(self.home, "codex", pin, apply=True)
        self.assertEqual((root/"VERSION").read_bytes(), b"edit")
        (root/"manifest.json").unlink()
        with self.assertRaises(ValueError):
            m.prompt(self.home, pin, "test")

    def test_link(self):
        from tools import refresh_single as m
        import os
        import subprocess
        root = build(self.home/".agents/skills", host="codex")
        link = root/"alias"
        if os.name == "nt":
            subprocess.run(["cmd", "/c", "mklink", "/J", str(link), str(root/"modules")],
                           check=True, capture_output=True)
        else:
            link.symlink_to(root/"modules")
        with self.assertRaises(ValueError):
            m.check(root)

    def test_hardlink(self):
        from tools import refresh_single as m
        root = build(self.home/".agents/skills", host="codex")
        (self.home/"alias").hardlink_to(root/"VERSION")
        with self.assertRaises(ValueError):
            m.check(root)

    def test_post_install(self):
        from tools import refresh_single as m
        for failure in ("none", "restore", "hash"):
            home = self.home/failure
            old = build(home/m.ROOTS["portable"], host="portable")
            pin = m.check(old)
            real = m.activate
            def replace(src, dst):
                if src.name in ("previous", "restore") and failure == "restore":
                    raise PermissionError
                real(src, dst)
                if src.name not in ("previous", "restore") or failure == "hash":
                    (dst/"VERSION").write_bytes(b"changed")
            work = old.parent.parent/"dev-council-updates"
            with patch.object(m, "build", lambda parent, host: build(parent, host="codex")), \
                    patch.object(m, "activate", replace), self.assertRaises((ValueError, PermissionError)):
                m.refresh(home, "portable", pin, apply=True)
            self.assertEqual((work/"active").exists(), failure != "none")
            self.assertEqual(len(list(work.glob("*/failed"))), 1)
            if failure == "none":
                self.assertEqual(m.check(old), pin)
            self.assertEqual(m.check(next(work.glob("*/previous"))), pin)

    def test_outer_links(self):
        import os
        import subprocess
        from tools import refresh_single as m
        for i in range(3):
            home = self.home/str(i)
            old = build(home/m.ROOTS["codex"], host="codex")
            pin = m.check(old)
            path = [old, old.parent, old.parent.parent][i]
            moved = home/"actual"
            path.rename(moved)
            if os.name == "nt":
                subprocess.run(["cmd", "/c", "mklink", "/J", str(path), str(moved)],
                               check=True, capture_output=True)
            else:
                path.symlink_to(moved)
            with self.assertRaises(ValueError):
                m.refresh(home, "codex", pin, apply=True)

    def test_cli(self):
        import os
        import subprocess
        import sys
        from tools import refresh_single as m
        root = build(self.home/m.ROOTS["portable"], host="portable")
        pin = m.check(root)
        cmd = [sys.executable, "-B", str(Path(m.__file__)), "portable", "--expect", pin.upper()]
        env = dict(os.environ, HOME=str(self.home), USERPROFILE=str(self.home))
        def run(*args):
            return subprocess.run(cmd+list(args), env=env, capture_output=True).returncode
        self.assertEqual(run(), 0)
        self.assertFalse((root.parent.parent/"dev-council-updates").exists())
        self.assertEqual(run("--prompt", "test"), 2)
        self.assertEqual(run("--apply"), 0)
        codex = build(self.home/m.ROOTS["codex"], host="codex")
        cmd[3] = "codex"
        cmd[-1] = m.check(codex).upper()
        self.assertEqual(run("--prompt", "test"), 0)
        self.assertEqual(m.check(root), pin)

    def test_output_failure(self):
        from tools import refresh_single as m
        root = build(self.home/m.ROOTS["portable"], host="portable")
        pin = m.check(root)
        with patch("builtins.print", side_effect=BrokenPipeError), self.assertRaises(BrokenPipeError):
            m.refresh(self.home, "portable", pin, apply=True)
        self.assertEqual(m.check(root), pin)
        self.assertFalse((root.parent.parent/"dev-council-updates/active").exists())
