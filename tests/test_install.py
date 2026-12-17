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
            (source / "assets").mkdir()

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

    def test_custom_security(self):
        bundle = Path(install.__file__).resolve().parent / "skills"
        alias = self.bundle.parent / "alias"
        install.create_link(self.bundle, alias)
        builtin = self.roots[0]
        builtin_sub = builtin / "sub"
        builtin_sub.mkdir(parents=True)
        with patch.object(Path, "home", return_value=self.bundle.parent):
            for root in [Path("."), Path(r"\\server\share"), alias, self.bundle / "missing",
                         bundle, bundle.parent, bundle / "dev-council", builtin, builtin.parent, builtin_sub]:
                with self.subTest(root=root), self.assertRaises(ValueError):
                    install.target_roots("custom", root)
        for bad_target in ("antigravity", "all", "codex"):
            with self.subTest(bad_target=bad_target), self.assertRaises(ValueError):
                install.target_roots(bad_target, None, layout="link")

    def test_custom_layouts(self):
        for layout in ("auto", "link", "copy"):
            root = self.bundle.parent / layout
            root.mkdir()
            roots = install.target_roots("custom", root, layout=layout)
            self.assertEqual(install.install(self.bundle, roots, layout=layout), 7)
            self.assertEqual(install.install(self.bundle, roots, True, layout), 7)
            self.assertEqual(install.is_link(root / "dev-council"), layout != "copy")

    def test_copy_verify_reports_new_resource_folder(self):
        root = self.bundle.parent / "copy-new"
        root.mkdir()
        roots = install.target_roots("custom", root, layout="copy")
        install.install(self.bundle, roots, layout="copy")
        self.assertTrue((root / "independent-review" / "assets").samefile(
            self.bundle / "independent-review" / "assets"))
        (self.bundle / "independent-review" / "references").mkdir()
        with self.assertRaisesRegex(ValueError, "missing resource link"):
            install.install(self.bundle, roots, True, "copy")

    def test_outdated_reinstall_preserves_other_skills(self):
        root = self.roots[-1]
        other = root / "unrelated-skill"
        other.mkdir(parents=True)
        (other / "SKILL.md").write_text("keep")
        install.install(self.bundle, [root])
        (self.bundle / "dev-council/SKILL.md").write_bytes(b"new")
        with self.assertRaisesRegex(ValueError, "Outdated"):
            install.install(self.bundle, [root], True)
        backup = self.bundle.parent / "backup"
        backup.mkdir()
        for name in install.SKILLS:
            (root / name).rename(backup / name)
        install.install(self.bundle, [root])
        self.assertEqual(install.install(self.bundle, [root], True), 7)
        self.assertEqual((other / "SKILL.md").read_text(), "keep")
