import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from tools import refresh_single as m


class Preview(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name).resolve() / "사용자 1"
        self.folder = self.home / ".my-dev-skills"
        self.folder.mkdir(parents=True)
        self.pref = self.folder / "preferences.json"
        self.pref.write_text("NEVER_COPY_CONTENT")
        env = patch.dict(os.environ, MY_DEV_SKILLS_HOME="")
        env.start()
        self.addCleanup(env.stop)

    def test_roundtrip(self):
        for host, parent in m.ROOTS.items():
            old = m.build(self.home/parent, host=host)
            pin = m.check(old)
            self.assertNotIn(str(self.pref), (old/"SKILL.md").read_text("utf8"))
            m.refresh(self.home, host, pin, bind_preview=True)
            self.assertEqual(m.check(old), pin)
            backup = m.refresh(self.home, host, pin, apply=True, bind_preview=True)
            self.assertEqual(m.check(backup), pin)
            text = (old/"SKILL.md").read_text("utf8")
            self.assertIn(str(self.pref), text)
            self.assertNotIn("NEVER_COPY_CONTENT", text)
            self.assertIn("환경 미관측", text)
            self.assertIn("저장값은 실제 경로·내용 대조", text)
            self.assertLessEqual(len(text.encode()), 8192)
            self.assertLess(text.index("읽기 전"), text.index(str(self.pref)))
            self.assertIn("설치 경로를 읽지", text)
            # Private prompt contract, not proof of model compliance.
            rule = next(line for line in text.splitlines() if "설치 프로필(로컬 전용)" in line)
            for term in ("상대", "충돌", "환경 미관측", "설치 시 고정, 활성 여부 미확인",
                         "재시도", "읽기 0회", "링크", "진행 중계", "미검증"):
                self.assertIn(term, rule)
            self.assertLess(rule.index("검사 성공"), rule.index("Get-Content -LiteralPath"))
            self.assertIn("-ErrorAction Stop", rule)
            new = m.check(old)
            self.assertNotEqual(new, pin)
            self.assertIsNone(m.refresh(self.home, host, new, apply=True, bind_preview=True))
            m.refresh(self.home, host, new, apply=True)
            self.assertEqual(m.check(old), pin)

    def test_hook_only(self):
        host = "portable"
        old = m.build(self.home/m.ROOTS[host], host=host)
        pin = m.check(old)
        for wrong in ("codex", "claude"):
            with self.assertRaisesRegex(ValueError, "portable"):
                m.refresh(self.home, wrong, pin, hook_preview=True)
        with self.assertRaisesRegex(ValueError, "portable"):
            m.refresh(self.home, host, pin, hook_preview=True, bind_preview=True)
        m.refresh(self.home, host, pin, hook_preview=True)
        self.assertEqual(m.check(old), pin)
        backup = m.refresh(self.home, host, pin, hook_preview=True, apply=True)
        self.assertEqual(m.check(backup), pin)
        text = (old/"SKILL.md").read_text("utf8")
        rule, = [x for x in text.splitlines() if x.startswith("- 실행 선택용 첫 미리보기")]
        for term in ("현재 턴", "시스템", "도구 호출 0회", "저장값 사용 제외", "핵심 질문", "미확인"):
            self.assertIn(term, rule)
        for term in ("Get-Content", "MY_DEV_SKILLS_HOME", str(self.pref), "NEVER_COPY_CONTENT"):
            self.assertNotIn(term, text)
        self.assertEqual(text.count("저장값 사용 / 단일 모델 / 모델 변경"), 1)
        self.assertIn("settings.py show", text)
        self.assertLessEqual(len(text.encode()), 8192)
        self.assertIn("지문 불일치·확인 불가 시 중단", text)
        self.assertIn("실행 방식(아래 미리보기 상태별)", text)
        self.assertIsNone(m.refresh(self.home, host, m.check(old), hook_preview=True, apply=True))
        m.refresh(self.home, host, m.check(old), apply=True)
        self.assertEqual(m.check(old), pin)

    def test_hook_template_and_cli(self):
        import hashlib
        import json
        import subprocess
        import sys
        result = subprocess.run([sys.executable, "-B", m.__file__, "portable",
                                 "--expect", "0"*64, "--hook-preview", "--prompt", "x"],
                                capture_output=True)
        self.assertEqual(result.returncode, 2)
        self.assertIn(b"--hook-preview requires", result.stderr)
        original = m.build
        for i, term in enumerate(("저장값 사용 / 단일 모델 / 모델 변경", "- mode(single/multi)")):
            def changed(parent, host):
                root = original(parent, host=host)
                entry = root/"SKILL.md"
                entry.write_bytes(entry.read_bytes().replace(term.encode(), b"unexpected"))
                manifest = root/"manifest.json"
                hashes = json.loads(manifest.read_bytes())
                hashes["SKILL.md"] = hashlib.sha256(entry.read_bytes()).hexdigest()
                manifest.write_text(json.dumps(hashes), encoding="utf8")
                return root
            with patch.object(m, "build", changed), self.assertRaisesRegex(ValueError, "Unexpected"):
                m.local_build(self.home/str(i), "portable", self.home, False, True)

    def test_override(self):
        other = self.home/"개인 설정"
        other.mkdir()
        path = other/"preferences.json"
        path.write_text("{}")
        os.environ["MY_DEV_SKILLS_HOME"] = str(other)
        self.assertEqual(m.preview_path(self.home), path)
        for name in ("$bad", "[test]", "a'b"):
            bad = self.home/name
            bad.mkdir()
            (bad/"preferences.json").write_text("{}")
            os.environ["MY_DEV_SKILLS_HOME"] = str(bad)
            with self.assertRaisesRegex(ValueError, "Unsupported preview path component"):
                m.preview_path(self.home)
        for invalid in ["relative", "C:foo", str(self.home.parent), str(other/".."),
                        str(self.home/"x\ny"), str(self.home/"bad`dir")]:
            os.environ["MY_DEV_SKILLS_HOME"] = invalid
            with self.assertRaises(ValueError):
                m.preview_path(self.home)

    def test_links_and_missing(self):
        import subprocess
        alias = self.home/"link"
        if os.name == "nt":
            subprocess.run(["cmd", "/c", "mklink", "/J", str(alias), str(self.folder)],
                           capture_output=True, check=True)
        else:
            alias.symlink_to(self.folder)
        os.environ["MY_DEV_SKILLS_HOME"] = str(alias)
        with self.assertRaises(ValueError):
            m.preview_path(self.home)
        os.environ["MY_DEV_SKILLS_HOME"] = ""
        (self.home/"alias").hardlink_to(self.pref)
        with self.assertRaises(ValueError):
            m.preview_path(self.home)
        self.pref.unlink()
        old = m.build(self.home/m.ROOTS["codex"], host="codex")
        pin = m.check(old)
        with self.assertRaises(OSError):
            m.refresh(self.home, "codex", pin, apply=True, bind_preview=True)
        self.assertEqual(m.check(old), pin)

        self.assertFalse((old.parent.parent/"dev-council-updates/active").exists())
        self.pref.write_text("{}")
        self.assertIsNotNone(m.refresh(self.home, "codex", pin, apply=True, bind_preview=True))

    def test_ancestor(self):
        import subprocess
        real = self.home.parent/"real"
        alias = self.home.parent/"alias"
        profile = real/"user"/".my-dev-skills"
        profile.mkdir(parents=True)
        (profile/"preferences.json").write_text("{}")
        if os.name == "nt":
            subprocess.run(["cmd", "/c", "mklink", "/J", str(alias), str(real)],
                           capture_output=True, check=True)
        else:
            alias.symlink_to(real)
        with self.assertRaises(ValueError):
            m.preview_path(alias/"user")

    def test_invalid_template_and_budget(self):
        def build(parent, host):
            root = parent/"dev-council"
            root.mkdir(parents=True)
            data = text.encode("utf8")
            (root/"SKILL.md").write_bytes(data)
            (root/"modules/build-verify").mkdir(parents=True)
            (root/"modules/build-verify/guide.md").write_bytes(b"")
            import hashlib
            import json
            hashes = {name: hashlib.sha256((root/name).read_bytes()).hexdigest()
                      for name in ("SKILL.md", "modules/build-verify/guide.md")}
            (root/"manifest.json").write_text(json.dumps(hashes))
            return root
        line = "- 실행 선택용 첫 미리보기\n"
        for i, text in enumerate(("empty", line*2, line + "x"*8192)):
            with patch.object(m, "build", build), self.assertRaises(ValueError):
                m.local_build(self.home/str(i), "codex", self.home, True)

    def test_retry_after_build_error(self):
        current = m.build(self.home/m.ROOTS["claude"], host="claude")
        pin = m.check(current)
        with patch.object(m, "local_build", side_effect=PermissionError), self.assertRaises(PermissionError):
            m.refresh(self.home, "claude", pin, apply=True, bind_preview=True)
        self.assertEqual(m.check(current), pin)
        self.assertFalse((current.parent.parent/"dev-council-updates/active").exists())
        backup = m.refresh(self.home, "claude", pin, apply=True, bind_preview=True)
        self.assertEqual(m.check(backup), pin)

    def test_cli_boundaries(self):
        import subprocess
        import sys
        with patch.dict(os.environ, HOME=str(self.home), USERPROFILE=str(self.home),
                        MY_DEV_SKILLS_HOME="~/.my-dev-skills"):
            self.assertEqual(m.preview_path(self.home), self.pref)
        for path in [r"\\server\share", "//server/share", str(self.home/"bad."), str(self.home/"bad ")]:
            os.environ["MY_DEV_SKILLS_HOME"] = path
            with self.assertRaises(ValueError):
                m.preview_path(self.home)
        result = subprocess.run([sys.executable, "-B", m.__file__, "codex", "--expect", "0"*64,
                                 "--bind-preview", "--prompt", "test"], capture_output=True)
        self.assertEqual(result.returncode, 2)
        self.assertIn(b"--prompt requires codex without --apply or --bind-preview", result.stderr)
