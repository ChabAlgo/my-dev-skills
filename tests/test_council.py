import hashlib
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch
from argparse import Namespace
from uuid import uuid4

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'skills/dev-council/scripts'))
import council


class CouncilTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        base = Path(temp.name)
        self.args = Namespace(stage='reverse-spec', level='strict', packet=base/'input',
                              command='run', timeout=10, out=base/'runs', summary=base/'notes')
        self.args.packet.write_bytes(b'example')
        self.args.summary.write_bytes(b'summary')
        self.member = dict(provider='codex', model='test', effort='high')
        self.config = dict(mode='single', members=[self.member], parallel=False, level='auto')
        self.enterContext(patch.object(council.settings, 'load', return_value=self.config))
        self.cli = self.enterContext(patch.object(council.providers, 'review', side_effect=self.review))

    def review(self, packet, model, **other):
        return dict(model=model, session=str(uuid4()),
                    text=f'OK\nSHA256: {hashlib.sha256(packet).hexdigest()}\nVERDICT: PASS')

    def first(self):
        self.assertEqual(council.round_one(self.args), 3)
        self.args.run_dir = next(self.args.out.iterdir())

    def test_single_strict(self):
        self.first()
        self.assertEqual(council.recheck(self.args), 0)
        self.assertEqual(self.cli.call_count, 5)

    def test_levels(self):
        for count, level in enumerate(['light','standard'], 1):
            self.args.level = level
            self.cli.reset_mock()
            self.assertEqual(council.round_one(self.args), 0)
            self.assertEqual(self.cli.call_count, count)

    def test_tamper(self):
        self.first()
        (self.args.run_dir/'main.json').write_bytes(b'{}')
        with self.assertRaises(ValueError):
            council.recheck(self.args)

    def test_stale(self):
        self.first()
        self.args.packet.write_bytes(b'changed')
        with self.assertRaises(ValueError):
            council.recheck(self.args)

    def test_failure(self):
        self.cli.side_effect = RuntimeError('failed')
        with self.assertRaises(RuntimeError):
            council.round_one(self.args)

    def test_duplicate(self):
        self.cli.side_effect = None
        self.cli.return_value = self.review(b'example','test')
        with self.assertRaises(ValueError):
            council.round_one(self.args)

    def test_wrong_model(self):
        self.cli.side_effect = None
        self.cli.return_value = self.review(b'example','other')
        with self.assertRaises(ValueError):
            council.round_one(self.args)

    def test_recursion(self):
        with patch.dict('os.environ', JK_REVIEW_DELEGATED_BY='claude'):
            with self.assertRaises(ValueError):
                council.guard()

    def test_recheck_retry(self):
        self.first()
        self.cli.side_effect = TimeoutError()
        with self.assertRaises(TimeoutError):
            council.recheck(self.args)
        self.cli.side_effect = self.review
        self.assertEqual(council.recheck(self.args), 0)
        with self.assertRaises(ValueError):
            council.recheck(self.args)
