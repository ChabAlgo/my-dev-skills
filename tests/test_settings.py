import contextlib
import io
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch, Mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'skills/dev-council/scripts'))
import settings


class SettingsTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        env = patch.dict(os.environ, MY_DEV_SKILLS_HOME=directory.name)
        env.start()
        self.addCleanup(env.stop)
        self.provider = Mock()
        self.provider.catalog.return_value = {'sample': ['high']}
        mock = patch.dict(sys.modules, providers=self.provider)
        mock.start()
        self.addCleanup(mock.stop)
        self.config = dict(mode='single', level='auto', parallel=True,
                           members=[dict(provider='codex', model='sample', effort='high')])

    def test_first_run_and_explicit_replacement(self):
        self.assertIsNone(settings.load())
        with patch('builtins.input', side_effect=['1']*7), contextlib.redirect_stderr(io.StringIO()):
            settings.save(settings.interactive())
        self.assertEqual(self.config, settings.load())
        changed = dict(self.config, parallel=False)
        with self.assertRaises(FileExistsError):
            settings.save(changed)
        self.assertEqual(self.config, settings.load())
        settings.save(changed, replace=True)
        self.assertEqual(changed, settings.load())

    def test_catalog_and_cache_do_not_change_choice(self):
        settings.save(self.config)
        self.provider.catalog.return_value = {'new': ['low']}
        self.assertIn('new', settings.lookup('codex')['models'])
        self.provider.catalog.return_value = {}
        self.assertEqual('cached', settings.lookup('codex')['source'])
        self.assertEqual(self.config, settings.load())

    def test_invalid_members_and_strength(self):
        with self.assertRaises(ValueError):
            settings.save(dict(self.config, mode='multi', members=self.config['members'] * 3))
        self.config['members'][0]['effort'] = 'unsupported'
        with self.assertRaises(ValueError):
            settings.save(self.config)
        self.assertIsNone(settings.load())

    def test_multi_and_atomic_failure(self):
        self.config.update(mode='multi', members=[
            dict(provider=p, model='sample-'+p, effort='high') for p in settings.PROVIDERS])
        settings.save(self.config)
        with patch('settings.os.replace', side_effect=OSError), self.assertRaises(OSError):
            settings.write_json(settings.home() / 'preferences.json', {}, True)
        self.assertEqual(self.config, settings.load())

    def test_legacy_duplicates(self):
        self.config.update(mode='multi', members=[
            dict(provider=p, model='sample', effort='high') for p in settings.PROVIDERS])
        settings.write_json(settings.home() / 'preferences.json', self.config, False)
        with contextlib.redirect_stderr(io.StringIO()) as err:
            self.assertEqual(settings.load(), self.config)
        self.assertIn('중복', err.getvalue())
        self.config['members'][0]['model'] = 'vendor/Sample-2026-01-02-high[1m]'
        with self.assertRaises(ValueError):
            settings.save(self.config, replace=True)
        self.config['members'][0].update(provider='ClaudeAgent', model='SAMPLE')
        with self.assertRaises(ValueError):
            settings.validate(self.config)
        self.assertEqual(settings.normalize_base_model('X/y-max-20261217'), 'y')
        self.assertEqual(settings.normalize_base_model('bedrock:claude-opus-5-5-v1:0'), 'claude-opus-5-5')
        self.assertEqual(settings.normalize_base_model('claude-opus-5-5-latest'), 'claude-opus-5-5')

    def test_dynamic_catalog(self):
        member = self.config['members'][0]
        member.update(provider='Remote.A-1', effort='very_high-2')
        with contextlib.redirect_stderr(io.StringIO()) as err:
            settings.save(self.config)
        self.assertIn('T3', err.getvalue())
        member.update(provider='antigravity')
        settings.save(self.config, replace=True, catalog_mode='t3')
        self.provider.catalog.assert_not_called()
        for field, value in [('provider', '../bad'), ('effort', '-flag')]:
            with self.assertRaises(ValueError):
                settings.validate(dict(self.config, members=[dict(member, **{field: value})]))

    def test_targets(self):
        settings.save(self.config)
        target = dict(providerInstanceId='remote', model='sample', options={
            'reasoningEffort': 'high', 'fastMode': False, 'ultracode': False, 'serviceTier': 'default'})
        doc = settings.save_t3_targets(dict(members=[target]))
        self.assertEqual(settings.load_t3_targets(), doc)
        for key in ('runtimeMode', 'sandbox', 'approvalPolicy', 'interactionMode', 'isolation',
                    'ultracode', 'fastMode', 'unknown', 'serviceTier', 'effort'):
            with self.subTest(key=key), self.assertRaises(ValueError):
                settings.save_t3_targets(dict(members=[dict(target, options={key: True})]), True)
        # Missing effort option when effort != default, mismatched effort, or multiple strength keys
        for bad_opts in ({}, {'fastMode': False}, {'reasoningEffort': 'low'},
                         {'reasoningEffort': 'high', 'effort': 'high'}):
            with self.subTest(bad_opts=bad_opts), self.assertRaises(ValueError):
                settings.save_t3_targets(dict(members=[dict(target, options=bad_opts)]), True)
        # effort='default' allows explicit catalog default in T3 targets to block parent inheritance
        default_cfg = dict(self.config, members=[dict(provider='codex', model='sample', effort='default')])
        settings.validate_targets(default_cfg, [dict(target, options={'reasoningEffort': 'low'})])
        with self.assertRaises(ValueError):
            settings.save_t3_targets(dict(doc, version=2), True)
        with (settings.home() / 'preferences.json').open('ab') as stream:
            stream.write(b' ')
        with self.assertRaises(ValueError):
            settings.load_t3_targets()

    def test_interactive_multi_order(self):
        answers = ['multi', '1', '1', '2', '1', '2', '2', 'other', '3', '2', 'third',
                   'high', 'medium', 'low', 'strict', '1', '1']
        with patch('builtins.input', side_effect=answers), contextlib.redirect_stderr(io.StringIO()) as err:
            config = settings.interactive()
        self.assertIn('중복', err.getvalue())
        self.assertEqual([m['effort'] for m in config['members']], ['high', 'medium', 'low'])

    def test_interactive_ephemeral_choice(self):
        answers = ['1', '1', '1', '1', '1', '1', '2']
        with patch('builtins.input', side_effect=answers), contextlib.redirect_stderr(io.StringIO()):
            config, persist = settings._interactive()
        self.assertEqual(config, self.config)
        self.assertFalse(persist)
        self.assertIsNone(settings.load())
