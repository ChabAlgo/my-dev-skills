"""--status / --update / --rollback safety tests. Everything runs in temporary folders."""
import contextlib
import io
import json
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import install  # noqa: E402

REPO = Path(__file__).resolve().parents[1]
V110 = Path(os.environ.get("MY_DEV_SKILLS_V110", REPO / "fixtures" / "v1.1.0")) / "skills"


def make_old_bundle(base):
    """v1.1.0-shaped bundle: resources/ folders, no assets/."""
    old = base / "old" / "skills"
    for name in install.SKILLS:
        (old / name / "resources").mkdir(parents=True)
        (old / name / "SKILL.md").write_text(f"old {name}\n")
        (old / name / "resources" / "tpl.md").write_text(f"tpl {name}\n")
    (old / "dev-council" / "scripts").mkdir()
    (old / "dev-council" / "scripts" / "council.py").write_text("print('old')\n")
    return old


def release_table(bundle):
    table = {}
    for name in install.SKILLS:
        files, odd = install.scan_tree(bundle / name)
        assert not odd
        table.update({f"{name}/{rel}": digest for rel, digest in files.items()})
    return table


def snapshot(root):
    """Shape of a skills root: entry -> link target, or (SKILL.md hash, {child: target})."""
    if not root.exists():
        return {}
    state = {}
    for entry in sorted(root.iterdir()):
        if install.is_link(entry):
            state[entry.name] = install.link_target(entry)
        else:
            state[entry.name] = (install.content_hash(entry / "SKILL.md"),
                                 {c.name: install.link_target(c) if install.is_link(c) else install.content_hash(c)
                                  for c in entry.iterdir() if c.name != "SKILL.md"})
    return state


class UpdateTests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.base = Path(tmp.name)
        self.bundle = self.base / "new" / "skills"
        for name in install.SKILLS:
            (self.bundle / name / "assets").mkdir(parents=True)
            (self.bundle / name / "references").mkdir()
            (self.bundle / name / "SKILL.md").write_text(f"new {name}\n")
            (self.bundle / name / "assets" / "form.md").write_text(f"form {name}\n")
            (self.bundle / name / "references" / "rule.md").write_text(f"rule {name}\n")
        (self.bundle.parent / "VERSION").write_text("1.2.0\n")
        self.old = make_old_bundle(self.base)
        patcher = patch.object(install, "RELEASE_HASHES", {"1.1.0": release_table(self.old)})
        patcher.start()
        self.addCleanup(patcher.stop)
        home = self.base / "home"
        self.claude = home / ".claude" / "skills"
        self.antigravity = home / ".gemini" / "config" / "skills"
        self.roots = [self.claude, self.antigravity]

    def install_old(self, roots=None):
        install.install(self.old, roots or self.roots)

    def states(self, roots=None):
        return {(root.name if root != self.antigravity else "ag", row.name): row.status.state
                for root, rows in install.inspect(self.bundle, roots or self.roots) for row in rows}

    # ---- status -----------------------------------------------------------

    def test_status_reports_missing_outdated_current(self):
        self.assertEqual(set(self.states().values()), {"missing"})
        self.install_old()
        report = dict(install.inspect(self.bundle, self.roots))
        for row in report[self.antigravity]:
            self.assertEqual(row.status.state, "outdated")
            self.assertIn("v1.1.0", row.status.detail)
            self.assertIn("이전 버전 링크 resources", row.status.detail)
            self.assertIn("새 링크 필요 assets", row.status.detail)
        for row in report[self.claude]:
            self.assertEqual(row.status.state, "outdated")
            self.assertIn("v1.1.0", row.status.detail)
        install.update(self.bundle, self.roots)
        self.assertEqual(set(self.states().values()), {"current"})

    def test_status_cli_is_read_only(self):
        self.install_old()
        before = {root: snapshot(root) for root in self.roots}
        out = io.StringIO()
        with patch.object(Path, "home", return_value=self.base / "home"), \
                patch.object(install, "__file__", str(self.bundle.parent / "install.py")), \
                contextlib.redirect_stdout(out):
            install.main(["all", "--status"])
        self.assertIn("outdated", out.getvalue())
        self.assertIn("Bundle v1.2.0", out.getvalue())
        self.assertEqual(before, {root: snapshot(root) for root in self.roots})
        self.assertFalse((self.claude.parent / install.BACKUPS).exists())

    def test_cli_rejects_bad_flag_combinations(self):
        for argv in (["all", "--dry-run"], ["all", "--update", "--backup", "x"],
                     ["all", "--update", "--rollback"], ["all", "--status", "--verify"]):
            with self.subTest(argv=argv), self.assertRaises(SystemExit), \
                    contextlib.redirect_stderr(io.StringIO()):
                install.main(argv)

    def test_crlf_copy_matches_known_original(self):
        self.install_old([self.antigravity])
        entry = self.antigravity / "dev-council" / "SKILL.md"
        entry.write_bytes(entry.read_bytes().replace(b"\r\n", b"\n").replace(b"\n", b"\r\n"))
        self.assertIn(b"\r\n", entry.read_bytes())
        row = install.inspect(self.bundle, [self.antigravity])[0][1][0]
        self.assertEqual(row.status.state, "outdated")

    # ---- update -----------------------------------------------------------

    def test_update_links_and_copy_with_backup(self):
        self.install_old()
        old_files = release_table(self.old)
        before = {root: snapshot(root) for root in self.roots}
        result = install.update(self.bundle, self.roots, stamp="s1")
        self.assertEqual(len(result), 2)
        self.assertEqual(install.install(self.bundle, self.roots, verify=True), 14)
        for name in install.SKILLS:
            ag = self.antigravity / name
            self.assertEqual(sorted(p.name for p in ag.iterdir()), ["SKILL.md", "assets", "references"])
            self.assertFalse(install.is_link(ag))
        for root in self.roots:
            backup = root.parent / install.BACKUPS / "update-s1"
            data = json.loads((backup / install.MANIFEST).read_text(encoding="utf-8"))
            self.assertEqual(data["state"], "complete")
            self.assertEqual(data["root"], str(root))
            self.assertEqual(snapshot(backup / "previous"), before[root])
        self.assertEqual(release_table(self.old), old_files)

    def test_update_is_noop_when_current_and_errors_when_absent(self):
        with self.assertRaisesRegex(ValueError, "기존 설치가 없습니다"):
            install.update(self.bundle, self.roots)
        install.install(self.bundle, self.roots)
        self.assertEqual(install.update(self.bundle, self.roots), [])
        self.assertFalse((self.claude.parent / install.BACKUPS).exists())

    def test_update_skips_uninstalled_app_and_adds_missing_skill(self):
        self.install_old([self.claude])
        os.rmdir(self.claude / "self-improvement") if os.name == "nt" else (self.claude / "self-improvement").unlink()
        result = install.update(self.bundle, self.roots, stamp="s1")
        self.assertEqual([root for root, _, _ in result], [self.claude])
        self.assertEqual(install.install(self.bundle, [self.claude], verify=True), 7)
        self.assertFalse(self.antigravity.exists())
        data = json.loads((self.claude.parent / install.BACKUPS / "update-s1" / install.MANIFEST).read_text("utf-8"))
        missing = [e for e in data["entries"] if e["name"] == "self-improvement"][0]
        self.assertEqual((missing["before"], missing["moved"]), ("missing", False))

    def test_dry_run_changes_nothing(self):
        self.install_old()
        before = {root: snapshot(root) for root in self.roots}
        result = install.update(self.bundle, self.roots, dry_run=True)
        self.assertEqual(sum(len(rows) for _, rows, _ in result), 14)
        self.assertEqual(before, {root: snapshot(root) for root in self.roots})
        self.assertFalse((self.claude.parent / install.BACKUPS).exists())

    def test_antigravity_inplace_resources_to_assets(self):
        """v1.2.0 extracted over v1.1.0: references now new, resources removed -> broken junction."""
        install.install(self.old, [self.antigravity])
        for name in install.SKILLS:
            for child in ("resources", "scripts"):
                target = self.old / name / child
                if target.exists():
                    for f in target.iterdir():
                        f.unlink()
                    target.rmdir()
        row = install.inspect(self.bundle, [self.antigravity])[0][1][0]
        self.assertEqual(row.status.state, "outdated")
        self.assertIn("끊어진 링크", row.status.detail)
        install.update(self.bundle, [self.antigravity], stamp="s1")
        self.assertEqual(install.install(self.bundle, [self.antigravity], verify=True), 7)
        install.rollback([self.antigravity], stamp="r1")
        self.assertTrue(install.is_link(self.antigravity / "dev-council" / "resources"))
        self.assertFalse((self.antigravity / "dev-council" / "resources").exists())

    def test_broken_skill_link_is_backed_up_not_deleted(self):
        self.install_old([self.claude])
        gone = self.base / "gone"
        gone.mkdir()
        dest = self.claude / "build-verify"
        os.rmdir(dest) if os.name == "nt" else dest.unlink()
        install.create_link(gone, dest)
        gone.rmdir()
        self.assertEqual(self.states([self.claude])[("skills", "build-verify")], "broken")
        install.update(self.bundle, [self.claude], stamp="s1")
        kept = self.claude.parent / install.BACKUPS / "update-s1" / "previous" / "build-verify"
        self.assertTrue(install.is_link(kept))

    # ---- user modification protection --------------------------------------

    def assert_blocked(self, pattern):
        before = {root: snapshot(root) for root in self.roots}
        with self.assertRaisesRegex(install.UpdateBlocked, pattern):
            install.update(self.bundle, self.roots)
        self.assertEqual(before, {root: snapshot(root) for root in self.roots})
        self.assertFalse((self.claude.parent / install.BACKUPS).exists())
        self.assertFalse((self.antigravity.parent / install.BACKUPS).exists())

    def test_modified_copy_skill_md_blocks_everything(self):
        self.install_old()
        (self.antigravity / "reverse-spec" / "SKILL.md").write_text("my edits\n")
        self.assert_blocked("reverse-spec")
        self.assertEqual((self.antigravity / "reverse-spec" / "SKILL.md").read_text(), "my edits\n")

    def test_user_file_in_copy_dir_blocks(self):
        self.install_old()
        (self.antigravity / "build-verify" / "notes.md").write_text("mine")
        self.assert_blocked("notes.md")

    def test_modified_link_target_blocks(self):
        self.install_old()
        (self.old / "project-memory" / "resources" / "tpl.md").write_text("customised")
        self.assert_blocked("resources/tpl.md")

    def test_extra_file_in_link_target_blocks(self):
        self.install_old()
        (self.old / "dev-council" / "scripts" / "local.py").write_text("x")
        self.assert_blocked("scripts/local.py")

    def test_foreign_directory_blocks(self):
        self.install_old([self.antigravity])
        own = self.claude / "dev-council"
        own.mkdir(parents=True)
        (own / "SKILL.md").write_text("someone else")
        self.assert_blocked("foreign")

    def test_pycache_is_ignored(self):
        self.install_old()
        cache = self.old / "dev-council" / "scripts" / "__pycache__"
        cache.mkdir()
        (cache / "council.cpython-311.pyc").write_bytes(b"\0")
        install.update(self.bundle, self.roots)
        self.assertTrue(cache.exists())

    # ---- failure recovery -------------------------------------------------

    def test_update_failure_restores_every_root(self):
        self.install_old()
        before = {root: snapshot(root) for root in self.roots}
        create = install.create_link

        def fail_in_antigravity(source, dest):
            if dest.parent.parent == self.antigravity and source.name == "assets" \
                    and dest.parent.name == "project-memory":
                raise PermissionError("simulated")
            create(source, dest)

        with patch.object(install, "create_link", fail_in_antigravity), self.assertRaises(PermissionError):
            install.update(self.bundle, self.roots, stamp="s1")
        self.assertEqual(before, {root: snapshot(root) for root in self.roots})
        for root in self.roots:
            backup = root.parent / install.BACKUPS / "update-s1"
            self.assertEqual(json.loads((backup / install.MANIFEST).read_text("utf-8"))["state"], "failed")
            self.assertEqual(list((backup / "previous").iterdir()), [])
        with self.assertRaisesRegex(ValueError, "되돌릴 업데이트 백업이 없습니다"):
            install.rollback(self.roots)
        install.update(self.bundle, self.roots, stamp="s2")
        self.assertEqual(install.install(self.bundle, self.roots, verify=True), 14)

    def test_update_failure_during_backup_move(self):
        self.install_old()
        before = {root: snapshot(root) for root in self.roots}
        real = os.rename
        calls = []

        def flaky(src, dst):
            calls.append(src)
            if len(calls) == 4:
                raise PermissionError("locked by app")
            real(src, dst)

        with patch.object(install.os, "rename", flaky), self.assertRaises(PermissionError):
            install.update(self.bundle, self.roots, stamp="s1")
        self.assertEqual(before, {root: snapshot(root) for root in self.roots})

    def test_invalid_backup_name_rejected_before_move(self):
        self.install_old()
        install.update(self.bundle, self.roots, stamp="s1")
        folder, manifest = install.list_backups(self.antigravity)[-1]
        manifest["entries"][0]["name"] = "../unrelated"
        install.write_manifest(folder, manifest)
        before = snapshot(self.antigravity)
        with self.assertRaisesRegex(ValueError, "Invalid backup"):
            install.rollback(self.roots)
        self.assertEqual(snapshot(self.antigravity), before)

    def test_rollback_restores_previous_install(self):
        self.install_old()
        before = {root: snapshot(root) for root in self.roots}
        install.update(self.bundle, self.roots, stamp="s1")
        after = {root: snapshot(root) for root in self.roots}
        self.assertEqual(install.rollback(self.roots, dry_run=True)[0][1].name, "update-s1")
        self.assertEqual(after, {root: snapshot(root) for root in self.roots})
        install.rollback(self.roots, stamp="r1")
        self.assertEqual(before, {root: snapshot(root) for root in self.roots})
        for root in self.roots:
            backup = root.parent / install.BACKUPS / "update-s1"
            self.assertEqual(json.loads((backup / install.MANIFEST).read_text("utf-8"))["state"], "rolled-back")
            self.assertEqual(snapshot(backup / "replaced-r1"), after[root])
        with self.assertRaisesRegex(ValueError, "되돌릴"):
            install.rollback(self.roots)

    def test_rollback_refuses_after_user_change(self):
        self.install_old()
        install.update(self.bundle, self.roots, stamp="s1")
        (self.antigravity / "dev-council" / "SKILL.md").write_text("edited after update")
        after = {root: snapshot(root) for root in self.roots}
        with self.assertRaisesRegex(install.UpdateBlocked, "dev-council"):
            install.rollback(self.roots)
        self.assertEqual(after, {root: snapshot(root) for root in self.roots})

    def test_rollback_refuses_link_target_and_subdir_mutations(self):
        # 1) Link install: edit, add, delete inside link target
        for action in ("edit", "add", "delete"):
            with self.subTest(mode="link", action=action):
                self.setUp()
                self.install_old([self.claude])
                install.update(self.bundle, [self.claude], stamp="s1")
                target_skill = self.bundle / "dev-council"
                if action == "edit":
                    (target_skill / "SKILL.md").write_text("tampered", encoding="utf-8")
                elif action == "add":
                    (target_skill / "extra.txt").write_text("extra", encoding="utf-8")
                else:
                    (target_skill / "references" / "rule.md").unlink()
                before = snapshot(self.claude)
                with self.assertRaisesRegex(install.UpdateBlocked, "dev-council"):
                    install.rollback([self.claude])
                self.assertEqual(snapshot(self.claude), before)

        # 2) Copy install: edit, add, delete inside subdir junction target
        for action in ("edit", "add", "delete"):
            with self.subTest(mode="copy", action=action):
                self.setUp()
                self.install_old([self.antigravity])
                install.update(self.bundle, [self.antigravity], stamp="s1")
                target_ref = self.bundle / "dev-council" / "references"
                if action == "edit":
                    (target_ref / "rule.md").write_text("tampered", encoding="utf-8")
                elif action == "add":
                    (target_ref / "extra.md").write_text("extra", encoding="utf-8")
                else:
                    (target_ref / "rule.md").unlink()
                before = snapshot(self.antigravity)
                with self.assertRaisesRegex(install.UpdateBlocked, "dev-council"):
                    install.rollback([self.antigravity])
                self.assertEqual(snapshot(self.antigravity), before)

    def test_rollback_refuses_tampered_backup_and_moved_flag(self):
        # 1) Tampered copy backup SKILL.md
        self.install_old([self.antigravity])
        install.update(self.bundle, [self.antigravity], stamp="s1")
        folder, manifest = install.list_backups(self.antigravity)[-1]
        (folder / "previous" / "dev-council" / "SKILL.md").write_text("tampered backup", encoding="utf-8")
        before = snapshot(self.antigravity)
        with self.assertRaisesRegex(install.UpdateBlocked, "변조"):
            install.rollback([self.antigravity])
        self.assertEqual(snapshot(self.antigravity), before)

        # 2) Swapped link backup target
        self.setUp()
        self.install_old([self.claude])
        install.update(self.bundle, [self.claude], stamp="s1")
        folder, manifest = install.list_backups(self.claude)[-1]
        decoy = self.base / "decoy_skill"
        decoy.mkdir()
        (decoy / "SKILL.md").write_text("decoy", encoding="utf-8")
        prev_link = folder / "previous" / "dev-council"
        if os.name == "nt":
            os.rmdir(prev_link)
        else:
            prev_link.unlink()
        install.create_link(decoy, prev_link)
        before = snapshot(self.claude)
        with self.assertRaisesRegex(install.UpdateBlocked, "변조"):
            install.rollback([self.claude])
        self.assertEqual(snapshot(self.claude), before)

        # 3) Mutated moved flag (True -> False) even when backup item is also deleted
        self.setUp()
        self.install_old([self.claude])
        install.update(self.bundle, [self.claude], stamp="s1")
        folder, manifest = install.list_backups(self.claude)[-1]
        prev_item = folder / "previous" / manifest["entries"][0]["name"]
        if os.name == "nt":
            os.rmdir(prev_item)
        else:
            prev_item.unlink()
        manifest["entries"][0]["moved"] = False
        manifest["entries"][0]["backup"] = None
        install.write_manifest(folder, manifest)
        before = snapshot(self.claude)
        with self.assertRaisesRegex(ValueError, "Invalid backup"):
            install.rollback([self.claude])
        self.assertEqual(snapshot(self.claude), before)

    def test_scan_tree_propagates_walk_error(self):
        def failing_walk(top, onerror=None, **kwargs):
            if onerror is not None:
                onerror(PermissionError("access denied"))
            return iter(())

        with patch.object(install.os, "walk", failing_walk):
            with self.assertRaises(PermissionError):
                install.scan_tree(self.bundle / "dev-council")

    def test_rollback_failure_restores_updated_state(self):
        self.install_old()
        install.update(self.bundle, self.roots, stamp="s1")
        after = {root: snapshot(root) for root in self.roots}
        real = os.rename
        calls = []

        def flaky(src, dst):
            calls.append(src)
            if len(calls) == 20:
                raise PermissionError("locked")
            real(src, dst)

        with patch.object(install.os, "rename", flaky), self.assertRaises(PermissionError):
            install.rollback(self.roots, stamp="r1")
        self.assertEqual(after, {root: snapshot(root) for root in self.roots})
        for root in self.roots:
            data = json.loads((root.parent / install.BACKUPS / "update-s1" / install.MANIFEST).read_text("utf-8"))
            self.assertEqual(data["state"], "complete")
        install.rollback(self.roots, stamp="r2")
        self.assertEqual(self.states(), {k: "outdated" for k in self.states()})

    def test_named_backup_rollback(self):
        self.install_old([self.claude])
        install.update(self.bundle, [self.claude], stamp="s1")
        with self.assertRaisesRegex(ValueError, "nope"):
            install.rollback([self.claude], backup_name="nope")
        install.rollback([self.claude], backup_name="update-s1", stamp="r1")
        self.assertEqual(set(self.states([self.claude]).values()), {"outdated"})


class KnownOriginalTests(unittest.TestCase):
    def test_embedded_tables_cover_every_skill(self):
        for version, table in install.RELEASE_HASHES.items():
            skills = {key.split("/", 1)[0] for key in table}
            self.assertEqual(skills, set(install.SKILLS), version)
            self.assertTrue(all(len(d) == 64 for d in table.values()))

    @unittest.skipUnless(V110.is_dir(), "skills-v1.1.0 reference copy not present")
    def test_v110_reference_copy_matches_embedded_hashes(self):
        self.assertEqual(release_table(V110), install.RELEASE_HASHES["1.1.0"])

    def test_current_bundle_is_not_flagged_as_modified(self):
        index = install.Index(REPO / "skills")
        for name in install.SKILLS:
            files, odd = install.scan_tree(REPO / "skills" / name)
            self.assertEqual((odd, index.unknown(name, files)), ([], []))


if __name__ == "__main__":
    unittest.main()
