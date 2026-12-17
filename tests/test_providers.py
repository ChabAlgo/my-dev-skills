import hashlib
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "skills/dev-council/scripts"))
import providers


class ProviderTests(unittest.TestCase):
    def test_missing_session_id(self):
        events = [{"type": "system", "subtype": "init", "model": "m", "tools": []},
                  {"type": "result", "is_error": False, "modelUsage": {"m": {}}, "result": "ok"}]
        with self.assertRaisesRegex(ValueError, "session ID"):
            providers._stream_result(events, "m", "claude", None)

    def test_relative_home(self):
        with patch.dict(os.environ, MY_DEV_SKILLS_HOME="relative"):
            with self.assertRaises(ValueError):
                providers.discover("codex")

    def test_missing_or_mismatched_codex_effort(self):
        thread = "01a27da9-8fe6-7a43-acd3-ed433a0aba0c"
        events = [{"type": "thread.started", "thread_id": thread}, {"type": "turn.completed"}]
        with tempfile.TemporaryDirectory() as home, patch.dict(os.environ, CODEX_HOME=home):
            with self.assertRaises(ValueError):
                providers._codex_result(events, "model", "high")
            path = Path(home) / "sessions/2026/03/01" / f"rollout-date-{thread}.jsonl"
            path.parent.mkdir(parents=True)
            path.write_text(json.dumps({"type": "turn_context", "payload": {"model": "model", "effort": "low"}}))
            with self.assertRaises(ValueError):
                providers._codex_result(events, "model", "high")
            self.assertEqual(providers._codex_result(events, "model", "low")[1], thread)

    def test_nonpacket_read_blocked(self):
        packet = Path.cwd() / "packet.txt"
        event = {"step_update": {"tool_name": "read_file", "tool_info": {"parameters": {"Path": "../file"}}}}
        with self.assertRaisesRegex(ValueError, "path"):
            providers._stream_result([event], "model", "antigravity", packet)

    def test_recursion(self):
        for guard in ("DEV_COUNCIL_WORKER", "JK_REVIEW_DELEGATED_BY"):
            with patch.dict(os.environ, {guard: "1"}), self.assertRaises(RuntimeError):
                providers.review("claude", "model", "high", b"data", 5)

    @patch.object(providers, "discover", return_value="claude")
    @patch.object(providers.subprocess, "run")
    def test_claude_evidence(self, run, discover):
        digest = hashlib.sha256(b"data").hexdigest()
        text = f"Evidence\nSHA256: {digest}\nVERDICT: PASS"
        run.return_value.returncode = 0
        for model, result in [("wrong", text), ("model", text.replace(digest, "bad")),
                              ("model", text + "\nVERDICT: PASS"), ("model", text)]:
            stream = [{"type": "system", "subtype": "init", "session_id": "abc", "model": model, "tools": []},
                      {"type": "result", "is_error": False, "modelUsage": {"model": {}}, "result": result}]
            run.return_value.stdout = "\n".join(map(json.dumps, stream)).encode()
            if model == "model" and result == text:
                review = providers.review("claude", "model", "default", b"data", 10, role="QA")
                self.assertEqual(review["text"], text)
                self.assertIn(b"QA", run.call_args.kwargs["input"])
                self.assertNotIn("--effort", run.call_args.args[0])
            else:
                with self.assertRaises(ValueError):
                    providers.review("claude", "model", "high", b"data", 10)

    def test_catalog_filters_hidden(self):
        with tempfile.TemporaryDirectory() as home, patch.dict(os.environ, CODEX_HOME=home):
            models = [{"slug": "new", "visibility": "list", "supported_reasoning_levels": [{"effort": "high"}]},
                      {"slug": "hidden", "visibility": "hide"}]
            (Path(home) / "models_cache.json").write_text(json.dumps({"models": models}))
            self.assertEqual(providers.catalog("codex"), {"new": ["high"]})

    def test_preflight(self):
        self.assertIsNone(providers.discover("remote"))
        self.assertEqual(providers.catalog("remote"), {})
        with self.assertRaises(providers.UnsupportedProviderError):
            providers.preflight([dict(provider="remote")])
        with patch.object(providers, "discover", return_value=None), self.assertRaisesRegex(
                providers.MissingCliError, "CLAUDE_CLI_PATH"):
            providers.preflight([dict(provider="claude")])

    def test_invalid_config(self):
        with tempfile.TemporaryDirectory() as home, patch.dict(os.environ, MY_DEV_SKILLS_HOME=home,
                                                              CLAUDE_CLI_PATH=""):
            (Path(home) / "providers.json").write_bytes(b"{")
            with self.assertRaises(providers.ProviderConfigError):
                providers.discover("claude")

    def test_validation(self):
        self.assertEqual(providers.normalize_packet(b"\xef\xbb\xbfA\r\nB\r"), b"A\nB\n")
        for bad in (" ", "OK\nSHA256: x", "VERDICT: BLOCK"):
            with self.assertRaises(ValueError):
                providers.validate_review_text(bad + "\nSHA256: x\nVERDICT: PASS", "x")
        self.assertFalse(providers.validate_review_text("issue\nSHA256: x\nVERDICT: BLOCK", "x"))
        self.assertTrue(providers.validate_review_text("OK\nSHA256: x\nVERDICT: PASS   \n  ", "x"))
        self.assertTrue(providers.validate_review_text("OK\nNONCE: n1\nSHA256: x\nVERDICT: PASS", "x", nonce="n1"))
        with self.assertRaises(ValueError):
            providers.validate_review_text("OK\nNONCE: wrong\nSHA256: x\nVERDICT: PASS", "x", nonce="n1")
        with self.assertRaises(ValueError):
            providers.validate_review_text("OK\nSHA256: x\nVERDICT: PASS", "x", nonce="n1")
