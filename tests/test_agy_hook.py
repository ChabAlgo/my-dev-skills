import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from tools import agy_hook as hook


class Hook(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name).resolve() / '한 글'
        self.folder = self.home / '.my-dev-skills'
        self.folder.mkdir(parents=True)
        self.file = self.folder / 'preferences.json'
        self.profile = dict(mode='single', level='auto', parallel=False,
                            members=[dict(provider='test', model='model-1', effort='low')])
        self.file.write_text(json.dumps(self.profile))
        self.event = dict(hookEventName='PreInvocation', invocationNum=0, initialNumSteps=1,
                          lastUserInput='/dev-council 미정인 기능 설계 secret-123')
        env = patch.dict(os.environ, MY_DEV_SKILLS_HOME='', DEV_COUNCIL_WORKER='', JK_REVIEW_DELEGATED_BY='')
        env.start()
        self.addCleanup(env.stop)

    def result(self, **change):
        return hook.reply(self.event | change, self.home)

    def test_scope(self):
        with patch.object(hook, 'snapshot', side_effect=AssertionError):
            for s in [None, '', '/dev-council-x 설계', 'a /dev-council 설계',
                      '/DEV-COUNCIL 설계', '/dev-council 오타 수정', '/dev-council 설명만']:
                self.assertEqual(self.result(lastUserInput=s), {})
            for key in [dict(invocationNum=1), dict(invocationNum=False), dict(hookEventName='Stop')]:
                self.assertEqual(self.result(**key), {})
            os.environ['DEV_COUNCIL_WORKER'] = '1'
            self.assertEqual(self.result(), {})

    def test_repeated(self):
        first = str(self.result()['injectSteps'])
        self.assertIn('model-1', first)
        self.assertNotIn('secret-123', first)
        self.assertNotIn(str(self.file), first)
        self.assertNotEqual(first, str(self.result()))
        other = self.home / 'other'
        other.mkdir()
        (other/'preferences.json').write_text(self.file.read_text().replace('model-1','model-2'))
        os.environ['MY_DEV_SKILLS_HOME'] = str(other)
        result = str(self.result(initialNumSteps=5))
        self.assertIn('model-2', result)
        self.assertNotIn('model-1', result)

    def test_bad(self):
        for s in ['relative', str(self.home/'..'), str(self.home.parent), str(self.home/'missing')]:
            os.environ['MY_DEV_SKILLS_HOME'] = s
            self.assertNotIn('model-1', str(self.result()))
        os.environ['MY_DEV_SKILLS_HOME'] = ''
        for data in ['{', 'x'*20000, json.dumps(self.profile | {'secret':'wrong'}),
                     self.file.read_text().replace('model-1','wrong message')]:
            self.file.write_text(data)
            self.assertIn('중단', str(self.result()))
            self.assertNotIn('wrong', str(self.result()))

    def test_first_use(self):
        with patch.object(hook, 'check', side_effect=PermissionError):
            self.assertIn('중단', str(self.result()))
        self.file.unlink()
        self.assertEqual(self.result(), {})
        self.folder.rmdir()
        self.assertEqual(self.result(), {})
        os.environ['MY_DEV_SKILLS_HOME'] = str(self.folder)
        self.assertIn('중단', str(self.result()))

    def test_worker(self):
        (self.home/'.dev-council-worker').touch()
        self.assertEqual(self.result(cwd=str(self.home)), {})

    def test_link(self):
        os.link(self.file, self.folder/'second')
        self.assertNotIn('model-1', str(self.result()))

    def test_identity(self):
        with patch.object(hook.os.path, 'samestat', return_value=False):
            self.assertIn('중단', str(self.result()))

    def test_collision(self):
        config = self.home/'.gemini/config'
        config.mkdir(parents=True)
        dst = config/'hooks.json'
        dst.write_text('unrelated')
        with patch.object(hook, "skill_pin", return_value="0"*64), self.assertRaises(FileExistsError):
            hook.configure(self.home, 'install')
        self.assertEqual(dst.read_text(), "unrelated")
        self.assertFalse((config/'dev-council-preview.py').exists())

    def test_rollback(self):
        config = self.home/'.gemini/config'
        config.mkdir(parents=True)
        original = Path.open
        def fail(p, *args, **kwargs):
            if p.name == "hooks.json":
                raise PermissionError
            return original(p, *args, **kwargs)
        with patch.object(hook, "skill_pin", return_value="0"*64), patch.object(Path, "open", fail), self.assertRaises(PermissionError):
            hook.configure(self.home, 'install')
        self.assertFalse(list(config.iterdir()))

    def test_schema(self):
        members = [dict(provider=k, model="one", effort="high") for k in ("claude", "test", "other")]
        cfg = self.profile | dict(mode="multi", members=members)
        self.file.write_text(json.dumps(cfg), encoding="utf-8-sig")
        self.assertIn("other", str(self.result()))
        members[1]["provider"] = "claudeAgent"
        self.file.write_text(json.dumps(cfg))
        self.assertIn("중단", str(self.result()))
        self.file.write_text('{"mode":"multi",'+json.dumps(self.profile)[1:])
        self.assertIn("중단", str(self.result()))
        self.assertEqual(self.result(lastUserInput="/dev-council DEV-COUNCIL-WORKER 설계"), {})
        os.environ["JK_REVIEW_DELEGATED_BY"] = "worker"
        self.assertEqual(self.result(), {})

    def test_junction(self):
        import subprocess
        alias = self.home/"alias"
        if os.name == "nt":
            subprocess.run(["cmd", "/c", "mklink", "/J", str(alias), str(self.folder)],
                           capture_output=True, check=True)
        else:
            alias.symlink_to(self.folder)
        os.environ["MY_DEV_SKILLS_HOME"] = str(alias)
        self.assertIn("중단", str(self.result()))

    def test_cli(self):
        import subprocess
        import sys
        root = self.home/".gemini/config/skills/dev-council"
        root.mkdir(parents=True)
        (root/"SKILL.md").write_bytes(b"test")
        (root/"manifest.json").write_text(json.dumps({"SKILL.md":hook.hashlib.sha256(b"test").hexdigest()}))
        env = dict(os.environ, HOME=str(self.home), USERPROFILE=str(self.home))
        def run(action):
            subprocess.run([sys.executable, "-I", "-S", "-B", "-X", "utf8", hook.__file__, action],
                           env=env, capture_output=True, check=True)
        run("install")
        run("verify")
        config = root.parent.parent
        cmd = json.loads((config/"hooks.json").read_bytes())["dev-council-preview"]["PreInvocation"][0]["command"]
        if os.name != "nt":
            import shlex
            cmd = shlex.split(cmd)
        def event(data):
            return json.loads(subprocess.run(cmd, env=env, input=data, capture_output=True, check=True).stdout)
        blob = json.dumps(self.event, ensure_ascii=False).encode()
        self.assertIn("model-1", str(event(blob)))
        for bad in [bytes([255]), b"[]", b'{"x":1,"x":2}', blob+b" "*1048576]:
            self.assertEqual(event(bad), {})
        run("remove")
        self.assertFalse((config/"hooks.json").exists())

    def test_setup(self):
        config = self.home/'.gemini/config'
        root = config/"skills/dev-council"
        root.mkdir(parents=True)
        (root/"SKILL.md").write_bytes(b"test")
        (root/"manifest.json").write_text(json.dumps({"SKILL.md":hook.hashlib.sha256(b"test").hexdigest()}))
        dst = config/'hooks.json'
        hook.configure(self.home, 'install')
        self.assertIn('-I -S -B', dst.read_text())
        with self.assertRaises(FileExistsError):
            hook.configure(self.home, 'install')
        raw = dst.read_bytes()
        dst.write_text('{}')
        with self.assertRaises(ValueError):
            hook.configure(self.home, 'remove')
        self.assertEqual(dst.read_text(), '{}')
        dst.write_bytes(raw)
        pin = hook.skill_pin(self.home)
        self.assertIn("injectSteps", hook.reply(self.event, self.home, pin))
        (root/"SKILL.md").write_bytes(b"changed")
        self.assertEqual(hook.reply(self.event, self.home, pin), {})
        hook.configure(self.home, 'remove')
        self.assertFalse(dst.exists())
