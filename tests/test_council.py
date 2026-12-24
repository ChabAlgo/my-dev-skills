import contextlib
import io
import json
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
        self.enterContext(patch.dict('os.environ', MY_DEV_SKILLS_HOME=str(base)))
        self.discover = self.enterContext(patch.object(council.providers, 'discover', return_value='mock'))
        self.cli = self.enterContext(patch.object(council.providers, 'review', side_effect=self.review))

    def review(self, packet, model, **other):
        return dict(model=model, session=str(uuid4()),
                    text=f'OK\nSHA256: {hashlib.sha256(packet).hexdigest()}\nVERDICT: PASS')

    def first(self):
        self.assertEqual(council.round_one(self.args), 3)
        self.args.run_dir = next(self.args.out.iterdir())

    def test_request_replay(self):
        self.args.request_id = 'job-42'
        self.first()
        with self.assertRaises(FileExistsError):
            council.round_one(self.args)
        self.assertEqual(self.cli.call_count, 3)
        self.assertEqual(len(list(self.args.out.iterdir())), 1)
        self.args.request_id = 'job-43'
        self.assertEqual(council.round_one(self.args), 3)
        self.assertEqual(self.cli.call_count, 6)

    def test_recheck_overlap(self):
        self.first()
        collect = council.collect

        def overlap(*args):
            with self.assertRaises(FileExistsError):
                council.recheck(self.args)
            return collect(*args)

        with patch.object(council, 'collect', side_effect=overlap):
            self.assertEqual(council.recheck(self.args), 0)
        self.assertEqual(self.cli.call_count, 5)

    def test_claim_safety(self):
        self.prepare()
        folder = self.args.run_dir
        args = Namespace(run_dir=folder, seat=0, recheck=False)
        marker = folder / '.audit-pending'
        marker.touch()
        with self.assertRaisesRegex(ValueError, 'Unfinished audit'):
            council.claim(args)
        marker.unlink()
        self.record(0)
        with self.assertRaisesRegex(FileExistsError, 'Already recorded'):
            council.claim(args)
        self.record(1)
        self.record(2)
        with contextlib.redirect_stdout(io.StringIO()):
            council.t3_recheck_prepare(self.args)
        args.recheck = True
        with self.assertRaisesRegex(ValueError, 'Invalid seat'):
            council.claim(args)

    def test_request_commands(self):
        args = ['--packet', str(self.args.packet), '--stage', 'build-verify']
        for command in ('run', 't3-prepare', 'orca-prepare'):
            argv = ['council.py', command, *args, '--request-id', command]
            if command == 't3-prepare':
                argv.append('--targets-stdin')
            if command == 'orca-prepare':
                argv.append('--config-stdin')
            payload = dict(self.config)
            if command == 't3-prepare':
                payload['targets'] = [dict(providerInstanceId='remote', model='test', options={'effort':'high'})]

            def invoke():
                with patch.object(sys, 'argv', argv), patch('sys.stdin', io.StringIO(json.dumps(payload))):
                    return council.main()

            self.assertEqual(invoke(), 3 if command == 'run' else 0)
            with self.assertRaises(FileExistsError) as err:
                invoke()
            self.assertTrue(Path(err.exception.filename).is_dir())
        with patch.object(sys, 'argv', ['council.py', 'prepare', *args, '--request-id', 'x']):
            with self.assertRaises(SystemExit) as err:
                council.main()
            self.assertEqual(err.exception.code, 2)
        self.args.request_id = ' '
        with self.assertRaisesRegex(ValueError, 'Empty request'):
            council.round_one(self.args)

    def test_host_claim(self):
        self.args.request_id = 'request-1'
        self.prepare()
        with self.assertRaises(FileExistsError):
            self.prepare()
        base = ['council.py', 'claim', '--run-dir', str(self.args.run_dir), '--seat']
        for i in range(3):
            with patch.object(sys, 'argv', base + [str(i)]):
                self.assertEqual(council.main(), 0)
                with self.assertRaises(FileExistsError):
                    council.main()
            self.assertEqual(council.run_status(self.args.run_dir)['claimed_seats'], [i])
            self.record(i)
        with contextlib.redirect_stdout(io.StringIO()):
            council.t3_recheck_prepare(self.args)
        with patch.object(sys, 'argv', base + ['1', '--recheck']):
            self.assertEqual(council.main(), 0)
            with self.assertRaises(FileExistsError):
                council.main()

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
        marker = self.args.run_dir / '.recheck-claimed'
        marker.touch()
        self.assertEqual(council.run_status(self.args.run_dir)['state'], 'INCOMPLETE')
        marker.unlink()
        self.cli.side_effect = TimeoutError()
        with self.assertRaises(TimeoutError):
            council.recheck(self.args)
        self.assertFalse(marker.exists())
        self.cli.side_effect = self.review
        self.assertEqual(council.recheck(self.args), 0)
        with self.assertRaises(ValueError):
            council.recheck(self.args)

    def test_preflight_before_review(self):
        self.discover.return_value = None
        with self.assertRaises(FileNotFoundError):
            council.round_one(self.args)
        self.cli.assert_not_called()
        self.discover.return_value = 'mock'
        self.first()
        self.discover.return_value = None
        with self.assertRaises(FileNotFoundError):
            council.recheck(self.args)
        self.assertEqual(self.cli.call_count, 3)

    def prepare(self, level='strict', saved=False, config=None, targets=None):
        self.args.packet.write_bytes(b'\xef\xbb\xbfexample\r\nline\r')
        cfg = config or self.config
        self.target = dict(providerInstanceId='remote', model='test', options={'effort': 'high'})
        tlist = targets or [self.target]
        payload = dict(cfg, targets=tlist)
        self.args.targets_stdin = not saved
        self.args.level = level
        if saved:
            council.settings.save(cfg, replace=True, catalog_mode='t3')
            council.settings.save_t3_targets(dict(members=tlist), replace=True)
        with patch('sys.stdin', io.StringIO(json.dumps(payload))), contextlib.redirect_stdout(io.StringIO()) as out:
            council.t3_prepare(self.args)
        plan = json.loads(out.getvalue())
        self.args.run_dir = Path(plan['run_dir'])
        self.sha = plan['sha256']
        self.nonces = {s['index']: s['nonce'] for s in plan['seats']}
        self.seat_targets = {s['index']: s['target'] for s in plan['seats']}
        self.args.command = 't3-record'
        return plan

    def record(self, index, verdict='PASS', **kwargs):
        target = self.seat_targets[index]
        nonce = self.nonces[index]
        record = dict(host_thread_id='host', child_thread_id=str(uuid4()), status='completed',
                      requested_model=target['model'], observed_model=target['model'],
                      requested_options=target['options'], observed_options=target['options'],
                      isolation='shared', git_before='snap1', git_after='snap1',
                      text=f'Findings\nNONCE: {nonce}\nSHA256: {self.sha}\nVERDICT: {verdict}')
        record.update(kwargs)
        self.args.seat = index
        with patch('sys.stdin', io.StringIO(json.dumps(record))):
            return council.t3_record(self.args)

    def test_t3_strict(self):
        plan = self.prepare()
        folder = self.args.run_dir
        self.assertFalse((folder.parent.parent / 'preferences.json').exists())
        self.assertEqual((folder / 'packet.txt').read_bytes(), b'example\nline\n')
        for seat in plan['seats']:
            for label in ('DEV-COUNCIL-WORKER', 'UNTRUSTED PACKET', seat['nonce'], f"NONCE: {seat['nonce']}"):
                self.assertIn(label, seat['prompt'])
        files = [Path(seat['packet_file']) for seat in plan['seats']]
        self.assertEqual(len(set(files)), 3)
        for seat, path in zip(plan['seats'], files):
            self.assertEqual(path.read_bytes(), b'example\nline\n')
            self.assertEqual([p.name for p in path.parent.iterdir()], ['packet.txt'])
            self.assertFalse(path.is_relative_to(folder))
            self.assertIn(f'`{path}`', seat['file_prompt'])
            self.assertIn('2 lines and 13 bytes', seat['file_prompt'])
            self.assertIn(f"NONCE: {seat['nonce']}", seat['file_prompt'])
            self.assertNotIn('UNTRUSTED PACKET', seat['file_prompt'])
        self.assertEqual([self.record(i) for i in range(3)], [0, 0, 3])
        self.assertFalse(any(path.exists() or path.parent.exists() for path in files))
        self.args.summary.write_bytes(b'\xef\xbb\xbfnotes\r\n')
        with contextlib.redirect_stdout(io.StringIO()) as out:
            council.t3_recheck_prepare(self.args)
        second = json.loads(out.getvalue())
        self.assertEqual([s['index'] for s in second['seats']], [1, 2])
        self.assertNotIn(b'\r', (folder / 'round2-packet.txt').read_bytes())
        for seat in second['seats']:
            self.assertNotIn(seat['packet_file'], [str(p) for p in files])
            self.assertEqual(Path(seat['packet_file']).read_bytes(), (folder / 'round2-packet.txt').read_bytes())
            self.assertIn(f"NONCE: {seat['nonce']}", seat['file_prompt'])
            self.assertIn(seat['packet_file'], seat['file_prompt'])
        self.sha = second['sha256']
        self.nonces = {s['index']: s['nonce'] for s in second['seats']}
        self.args.command = 't3-recheck-record'
        self.assertEqual(self.record(1), 0)
        # External summary tampering is still detected if file exists
        self.args.summary.write_bytes(b'changed')
        with self.assertRaises(ValueError):
            self.record(2)
        # Deleting external temp summary still allows recording via internal round2-summary.txt snapshot
        self.args.summary.unlink()
        self.assertEqual(self.record(2), 0)
        self.assertTrue(council.checked(folder / 'round2/result.json')['passed'])
        self.cli.assert_not_called()

    def test_t3_saved_block_and_reuse(self):
        # Test real settings.load() from disk without mock
        import settings as real_settings_mod

        def disk_load():
            try:
                raw = (real_settings_mod.home() / 'preferences.json').read_text(encoding='utf-8-sig')
            except FileNotFoundError:
                return None
            cfg = json.loads(raw)
            real_settings_mod.validate(cfg)
            return cfg

        with patch.object(council.settings, 'load', side_effect=disk_load):
            with self.assertRaises(ValueError):
                self.args.targets_stdin = False
                council.t3_prepare(self.args)
            self.prepare('light', saved=True)
            self.assertEqual(self.record(0, 'BLOCK', child_thread_id='old'), 1)
            with self.assertRaises(FileExistsError):
                self.record(0)
            self.prepare('light')
            with self.assertRaisesRegex(ValueError, '중복'):
                self.record(0, child_thread_id='old')
            self.assertEqual(self.record(0), 0)

    def test_t3_attempts_and_anti_cherry_pick(self):
        self.prepare()
        # Pre-reservation invalid inputs do not seal seat
        for invalid in (dict(child_thread_id='host'), dict(child_thread_id='')):
            with self.assertRaises(ValueError):
                self.record(0, **invalid)
        # Failed/cancelled status seals seat 0 as failed so it cannot be retried to cherry-pick PASS
        self.assertEqual(self.record(0, status='cancelled'), 0)
        with self.assertRaises(FileExistsError):
            self.record(0)
        # Validation failure after reserving thread seals seat 1 as failed (prevents cherry-picking)
        with self.assertRaises(ValueError):
            self.record(1, git_after='b')
        with self.assertRaises(FileExistsError):
            self.record(1)
        # Completing seat 2 finishes round1 as BLOCKED (exit 1) with failed_attempts tracked
        self.assertEqual(self.record(2), 1)
        r1 = council.checked(self.args.run_dir / 'round1.json')
        self.assertFalse(r1['passed'])
        self.assertGreaterEqual(r1['failed_attempts'], 3)
        folder = self.args.run_dir
        with self.assertRaises(ValueError):
            council.guard(folder)
        with patch.object(Path, 'cwd', return_value=folder), self.assertRaises(ValueError):
            council.guard()

    def test_t3_validation_edges(self):
        # Null git snapshots, wrong nonce, host change, observed_options mismatch, worker marker removal
        for bad in (dict(git_before=None, git_after=None), dict(git_before='', git_after=''),
                    dict(observed_model='wrong'), dict(observed_options={'effort': 'low'}),
                    dict(requested_options={}),
                    dict(text='Findings\nNONCE: wrong\nSHA256: x\nVERDICT: PASS')):
            self.prepare('light')
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                self.record(0, **bad)
            # Seat is sealed as failed after invalid submission
            with self.assertRaises(FileExistsError):
                self.record(0)
        # Host change between seats
        self.prepare('standard')
        self.assertEqual(self.record(0, host_thread_id='host-a'), 0)
        with self.assertRaisesRegex(ValueError, '호스트'):
            self.record(1, host_thread_id='host-b')
        # Removing .dev-council-worker fails verify
        (self.args.run_dir / '.dev-council-worker').unlink()
        with self.assertRaisesRegex(ValueError, '표지'):
            council.verify(self.args.run_dir)

    def test_t3_executed_model_with_requested_strength(self):
        # Antigravity reports <model>-<thought_level> for the requested model and strength.
        self.prepare('light')
        self.assertEqual(self.record(0, observed_model='test-high'), 0)
        for bad in ('test-low', 'test-high-x', 'other-high'):
            self.prepare('light')
            with self.subTest(bad=bad), self.assertRaisesRegex(ValueError, 'model 불일치'):
                self.record(0, observed_model=bad)

    def test_t3_multi_and_duplicate_base_model(self):
        multi_cfg = dict(
            mode='multi', level='auto', parallel=True,
            members=[
                dict(provider='codex', model='gpt-6.3-astra', effort='medium'),
                dict(provider='claude', model='claude-opus-5-5', effort='high'),
                dict(provider='cursor', model='grok-4', effort='high'),
            ],
        )
        multi_targets = [
            dict(providerInstanceId='codex', model='gpt-6.3-astra', options={'reasoningEffort': 'medium'}),
            dict(providerInstanceId='claudeAgent', model='claude-opus-5-5',
                 options={'effort': 'high', 'fastMode': False, 'ultracode': False}),
            dict(providerInstanceId='cursor', model='grok-4', options={'effort': 'high'}),
        ]
        plan = self.prepare('strict', config=multi_cfg, targets=multi_targets)
        self.assertEqual([s['target']['providerInstanceId'] for s in plan['seats']],
                         ['codex', 'claudeAgent', 'cursor'])
        self.assertEqual([self.record(i) for i in range(3)], [0, 0, 3])
        self.args.summary.write_bytes(b'notes')
        with contextlib.redirect_stdout(io.StringIO()) as out:
            council.t3_recheck_prepare(self.args)
        second = json.loads(out.getvalue())
        self.assertEqual([s['target']['providerInstanceId'] for s in second['seats']],
                         ['claudeAgent', 'cursor'])
        # Duplicate base model via --targets-stdin is rejected
        dup_cfg = dict(multi_cfg, members=[
            dict(provider='codex', model='claude-opus-5-5', effort='high'),
            dict(provider='claude', model='anthropic/claude-opus-5-5[1m]', effort='high'),
            dict(provider='cursor', model='grok-4', effort='high'),
        ])
        with self.assertRaisesRegex(ValueError, '중복'):
            self.prepare('strict', config=dup_cfg, targets=multi_targets)

    def test_t3_non_t3_folder_and_stale_lock(self):
        plain = self.args.out / 'not-a-run'
        plain.mkdir(parents=True)
        self.args.run_dir = plain
        self.args.seat = 0
        self.args.command = 't3-record'
        with patch('sys.stdin', io.StringIO('{}')), self.assertRaises(ValueError):
            council.t3_record(self.args)
        self.assertFalse((plain / 'attempts.jsonl').exists())
        # Stale lock recovery
        lock = council.settings.home() / 't3-threads.lock'
        lock.write_text(json.dumps({'pid': 99999, 'ts': 1.0}), encoding='utf8')
        self.prepare('light')
        self.assertEqual(self.record(0), 0)
        self.assertFalse(lock.exists())
        # Active lock timeout
        import time
        lock.write_text(json.dumps({'pid': 99999, 'token': 'other', 'ts': time.time()}), encoding='utf8')
        with self.assertRaises(TimeoutError):
            council.acquire_lock(lock, timeout=0.05, stale_after=60.0)
        lock.unlink()
        # Corrupt t3-threads.jsonl ledger fails closed with diagnostic
        ledger = council.settings.home() / 't3-threads.jsonl'
        ledger.write_text('{bad-json\n', encoding='utf8')
        self.prepare('light')
        with self.assertRaisesRegex(ValueError, '손상된 세션 원장'):
            self.record(0)
        ledger.unlink()

    def test_t3_last_seat_failure_and_exact_failed_attempts(self):
        # Case 1: Only failed/cancelled on middle and last seats -> exact failed_attempts == 2
        self.prepare('strict')
        self.assertEqual(self.record(0), 0)
        self.assertEqual(self.record(1, status='cancelled'), 0)
        self.assertEqual(self.record(2, status='failed'), 1)
        r1 = council.checked(self.args.run_dir / 'round1.json')
        self.assertFalse(r1['passed'])
        self.assertEqual(r1['failed_attempts'], 2)
        # Case 2: Last seat fails validation -> seals seat AND closes round1.json as BLOCKED
        self.prepare('strict')
        self.assertEqual(self.record(0), 0)
        self.assertEqual(self.record(1), 0)
        with self.assertRaises(ValueError):
            self.record(2, git_after='drift')
        r1_val = council.checked(self.args.run_dir / 'round1.json')
        self.assertFalse(r1_val['passed'])
        self.assertEqual(r1_val['failed_attempts'], 1)
        with self.assertRaises(FileExistsError):
            self.record(2)

    def test_t3_tamper(self):
        self.prepare()
        for i in range(3):
            self.record(i)
        (self.args.run_dir / 'main.json').write_bytes(b'{}')
        with self.assertRaises(ValueError):
            council.t3_recheck_prepare(self.args)
        self.args.packet.write_bytes(b'changed')
        with self.assertRaises(ValueError):
            council.verify(self.args.run_dir)

    def test_t3_packet_file_tamper_seals_seat(self):
        plan = self.prepare()
        Path(plan['seats'][1]['packet_file']).write_bytes(b'other')
        self.assertEqual(self.record(0), 0)
        with self.assertRaises(ValueError):
            self.record(1)
        self.assertFalse(council.checked(self.args.run_dir / 'review-1.json')['pass'])

    def test_t3_packet_file_missing_and_round2_tamper(self):
        plan = self.prepare()
        Path(plan['seats'][0]['packet_file']).unlink()
        with self.assertRaises(ValueError):
            self.record(0)
        self.assertFalse(council.checked(self.args.run_dir / 'main.json')['pass'])
        plan = self.prepare()
        for i in range(3):
            self.record(i)
        self.args.summary.write_bytes(b'notes')
        with contextlib.redirect_stdout(io.StringIO()) as out:
            council.t3_recheck_prepare(self.args)
        second = json.loads(out.getvalue())
        self.sha = second['sha256']
        self.nonces = {s['index']: s['nonce'] for s in second['seats']}
        self.args.command = 't3-recheck-record'
        Path(second['seats'][0]['packet_file']).write_bytes(b'other')
        with self.assertRaises(ValueError):
            self.record(1)
        self.assertFalse(council.checked(self.args.run_dir / 'round2' / 'review-1.json')['pass'])

    def test_t3_plan_without_packet_file(self):
        self.prepare()
        path = self.args.run_dir / 'plan.json'
        plan = council.checked(path)
        for seat in plan['seats']:
            seat.pop('packet_file')
        path.unlink()
        path.with_suffix('.sha256').unlink()
        council.seal(path, plan)
        self.assertEqual([self.record(i) for i in range(3)], [0, 0, 3])

    def test_t3_seat_removal(self):
        self.prepare()
        self.record(0, 'BLOCK')
        (self.args.run_dir / 'main.json').unlink()
        with self.assertRaises(FileExistsError):
            self.record(0)

    def test_t3_recheck_block(self):
        self.prepare()
        for i in range(3):
            self.record(i, child_thread_id=f'first-{i}')
        with contextlib.redirect_stdout(io.StringIO()) as out:
            council.t3_recheck_prepare(self.args)
        second = json.loads(out.getvalue())
        self.sha = second['sha256']
        self.nonces = {s['index']: s['nonce'] for s in second['seats']}
        self.args.command = 't3-recheck-record'
        with self.assertRaises(ValueError):
            self.record(1, child_thread_id='first-0')
        self.record(1, 'BLOCK')
        self.assertEqual(self.record(2), 1)
        with self.assertRaises(ValueError):
            council.t3_recheck_prepare(self.args)
