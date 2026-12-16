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
            dict(provider=p, model='sample', effort='high') for p in settings.PROVIDERS])
        settings.save(self.config)
        with patch('settings.os.replace', side_effect=OSError), self.assertRaises(OSError):
            settings.write_json(settings.home() / 'preferences.json', {}, True)
        self.assertEqual(self.config, settings.load())
