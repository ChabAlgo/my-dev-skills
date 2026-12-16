from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import install


class InstallTests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        base = Path(tmp.name)
        self.bundle = base / "bundle"
        self.roots = [base / name for name in install.TARGETS.values()]
        for name in install.SKILLS:
            source = self.bundle / name
            source.mkdir(parents=True)
            (source / "SKILL.md").write_text(name)
            (source / "resources").mkdir()

    def test_all_verify_and_conflict(self):
        self.assertEqual(install.install(self.bundle, self.roots), 21)
        self.assertFalse(install.is_link(self.roots[-1] / "dev-council"))
        self.assertEqual(install.install(self.bundle, self.roots, verify=True), 21)
        with self.assertRaises(FileExistsError):
            install.install(self.bundle, self.roots)
        self.assertEqual(install.install(self.bundle, self.roots, verify=True), 21)

    def test_broken_link_is_conflict(self):
        dest = self.roots[-1] / install.SKILLS[-1]
        dest.parent.mkdir(parents=True)
        target = self.bundle / "vanishing"
        target.mkdir()
        install.create_link(target, dest)
        target.rmdir()
        with self.assertRaises(FileExistsError):
            install.install(self.bundle, self.roots)
        self.assertTrue(install.is_link(dest))
        self.assertFalse(self.roots[0].exists())

    def test_existing_directory_preserved(self):
        dest = self.roots[-1] / install.SKILLS[-1]
        dest.mkdir(parents=True)
        (dest / "local").write_text("keep")
        with self.assertRaises(FileExistsError):
            install.install(self.bundle, self.roots)
        self.assertEqual((dest / "local").read_text(), "keep")
        self.assertFalse(self.roots[0].exists())

    def test_rollback(self):
        create = install.create_link

        def fail_third(source, dest):
            if self.roots[-1] in dest.parents:
                raise PermissionError("simulated")
            create(source, dest)

        with patch.object(install, "create_link", fail_third):
            with self.assertRaises(PermissionError):
                install.install(self.bundle, self.roots)
        for root in self.roots:
            self.assertEqual(list(root.iterdir()), [])
        for name in install.SKILLS:
            self.assertEqual((self.bundle / name / "SKILL.md").read_text(), name)

    def test_undiscoverable_antigravity_junction(self):
        root = self.roots[-1]
        root.mkdir(parents=True)
        source = self.bundle / "dev-council"
        dest = root / "dev-council"
        install.create_link(source, dest)
        with self.assertRaises(ValueError):
            install.verify_link(source, dest)
