import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

SCRIPTS = Path(__file__).resolve().parents[1] / "skills/dev-council/scripts"


class OrcaTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        (self.root / "packet").write_bytes(b"example\r\n")
        self.config = dict(mode="single", level="strict", parallel=True,
                           members=[dict(provider="codex", model="example", effort="medium")])

    def call(self, *args, data=None, code=0, script="council.py"):
        result = subprocess.run([sys.executable, "-X", "utf8", "-B", str(SCRIPTS / script), *args],
                                input=json.dumps(data), capture_output=True, encoding="utf8",
                                cwd=self.root, env=dict(os.environ, MY_DEV_SKILLS_HOME=str(self.root)))
        self.assertEqual(result.returncode, code, result.stderr)
        return result.stdout

    def prepare(self, saved=False):
        options = [] if saved else ["--config-stdin"]
        if self.config["level"] == "light":
            options.extend(["--confirmed-lower", "--level", "light"])
        self.plan = json.loads(self.call("orca-prepare", "--stage", "build-verify", "--packet",
                                         "packet", *options, data=None if saved else self.config))
        self.run_dir = self.plan["run_dir"]
        self.command = "orca-record"

    def record(self, i, code=0, verdict="PASS", **extra):
        seat = next(s for s in self.plan["seats"] if s["index"] == i)
        key = self.command + str(i)
        data = dict(agent="codex", task_id="task" + key, dispatch_id="dispatch" + key,
                    outcome="succeeded", host_thread_id="host", child_thread_id=key,
                    requested_model="example", requested_options={"effort": "medium"},
                    status="completed", isolation="shared", git_before="a", git_after="a",
                    text=f"reason\nNONCE: {seat['nonce']}\nSHA256: {self.plan['sha256']}\nVERDICT: {verdict}")
        self.call(self.command, "--run-dir", self.run_dir, "--seat", str(i), "--stdin",
                  data=dict(data, **extra), code=code)

    def status(self):
        return json.loads(self.call("resume", "--run-dir", self.run_dir))

    def test_strict(self):
        self.call("setup", "--catalog-mode", "orca", "--stdin", data=self.config, script="settings.py")
        self.prepare(saved=True)
        seat = self.plan["seats"][0]
        self.assertIn(seat["file_prompt"], seat["orca"]["create"][-1])
        self.assertEqual(seat["orca"]["start"][-6:],
                         ["--agent", "codex", "--model", "example", "--effort", "medium"])
        self.assertEqual(self.status()["next"], "orca-record")
        self.command = "t3-record"
        self.record(0, code=2)
        self.command = "orca-record"
        self.record(0)
        self.record(1, code=2, child_thread_id="orca-record0")
        self.record(1, code=2, task_id="taskorca-record0")
        self.record(1, code=2, dispatch_id="dispatchorca-record0")
        self.record(1)
        self.record(2, code=3)
        self.assertEqual(self.status()["next"], "orca-recheck-prepare")
        (self.root / "notes").write_bytes(b"summary")
        self.plan = json.loads(self.call("orca-recheck-prepare", "--run-dir", self.run_dir,
                                         "--summary", "notes"))
        self.command = "orca-recheck-record"
        self.assertEqual(self.status()["next"], self.command)
        self.record(1, code=2, task_id="taskorca-record1")
        self.record(1, code=2, dispatch_id="dispatchorca-record2")
        self.record(1, code=2, child_thread_id="orca-record0")
        self.record(1)
        self.record(2)
        self.assertEqual(self.status()["state"], "PASS")

    def test_block_despite_success(self):
        self.config["level"] = "light"
        self.prepare()
        self.record(0, verdict="BLOCK", code=1)
        self.assertEqual(self.status()["state"], "BLOCKED")

    def test_invalid_worker(self):
        self.prepare()
        self.record(0, agent="another", code=2)
        self.record(1, task_id="  ", code=2)
        self.record(2, dispatch_id="  ", code=2)
        self.assertEqual(self.status()["state"], "BLOCKED")

    def test_failed_outcome(self):
        self.prepare()
        self.record(0, outcome="failed", code=2)
        self.assertFalse(json.loads((Path(self.run_dir) / "main.json").read_bytes())["pass"])

    def test_multi_without_t3_sidecar(self):
        self.config.update(mode="multi", members=self.config["members"] + [
            dict(provider="claudeAgent", model="other", effort="default"),
            dict(provider="copilot", model="third", effort="high")])
        self.prepare()
        argv = self.plan["seats"][1]["orca"]["start"]
        self.assertEqual(argv[-4:], ["--agent", "claude", "--model", "other"])
        self.assertFalse((self.root / "preferences.json").exists())
