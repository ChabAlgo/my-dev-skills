import json
from pathlib import Path
import shutil
import stat
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
import warnings
import zipfile

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import install  # noqa: E402
from tools import delivery_check, trigger_eval  # noqa: E402


def _run_py(script: Path, *args: str, cwd: Path = ROOT) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, "-X", "utf8", "-B", str(script), *args],
        cwd=str(cwd),
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=False,
    )


def _copy_repo_snapshot(dest: Path) -> None:
    ignore = shutil.ignore_patterns(".git", "__pycache__", "*.pyc", ".pytest_cache", ".council_runs")
    shutil.copytree(ROOT, dest, ignore=ignore, dirs_exist_ok=True)


def _init_git_repo(repo_dir: Path) -> None:
    for cmd in (
        ["git", "init"],
        ["git", "config", "user.email", "test@example.invalid"],
        ["git", "config", "user.name", "Delivery Test"],
        ["git", "add", "-A"],
    ):
        proc = subprocess.run(cmd, cwd=str(repo_dir), capture_output=True, text=True, check=False)
        if proc.returncode != 0:
            raise RuntimeError(f"git command failed ({cmd}): {proc.stderr}")


class TriggerDatasetTests(unittest.TestCase):
    def test_skills_match_installer(self):
        self.assertEqual(trigger_eval.SKILLS, install.SKILLS)
        self.assertEqual(delivery_check.SKILLS, install.SKILLS)

    def test_master_dataset_valid_and_balanced(self):
        data, digest = trigger_eval.load_dataset(trigger_eval.DEFAULT_DATASET)
        self.assertEqual(len(digest), 64)
        report = trigger_eval.validate_dataset(data)
        self.assertTrue(report["ok"], msg=report["errors"])
        self.assertEqual(report["total_cases"], 105)
        self.assertEqual(report["counts_by_category"], {"positive": 35, "negative": 35, "boundary": 35})
        self.assertLess(report["max_observed_jaccard"], 0.65)
        for skill in install.SKILLS:
            self.assertEqual(
                report["counts_by_skill"][skill],
                {"positive": 5, "negative": 5, "boundary": 5},
            )
            boundary_flags = {
                c["expected_trigger"]
                for c in data["cases"]
                if c["skill"] == skill and c["category"] == "boundary"
            }
            self.assertEqual(boundary_flags, {True, False}, f"{skill} boundary should include both True and False")

    def test_validator_rejects_duplicates_and_implicit_dev_council(self):
        data, _ = trigger_eval.load_dataset(trigger_eval.DEFAULT_DATASET)
        broken = json.loads(json.dumps(data))
        broken["cases"][1]["prompt"] = broken["cases"][0]["prompt"]
        broken["cases"][0]["prompt"] = "명시 호출 없이 일반적인 요청만 작성한 문장입니다."
        report = trigger_eval.validate_dataset(broken)
        self.assertFalse(report["ok"])
        joined = "\n".join(report["errors"])
        self.assertIn("dev-council positive prompt must explicitly name", joined)

        broken2 = json.loads(json.dumps(data))
        broken2["cases"][20]["prompt"] = broken2["cases"][19]["prompt"]
        report2 = trigger_eval.validate_dataset(broken2)
        self.assertFalse(report2["ok"])
        self.assertTrue(any("duplicate" in e.lower() for e in report2["errors"]))


class TriggerBlindExportAndScoreTests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.base = Path(tmp.name)

    def test_blind_export_separates_labels_without_leakage(self):
        prompts_a = self.base / "a" / "prompts.jsonl"
        labels_a = self.base / "a" / "labels.json"
        prompts_b = self.base / "b" / "prompts.jsonl"
        labels_b = self.base / "b" / "labels.json"

        meta_a = trigger_eval.export_blind(trigger_eval.DEFAULT_DATASET, prompts_a, labels_a, seed=120)
        meta_b = trigger_eval.export_blind(trigger_eval.DEFAULT_DATASET, prompts_b, labels_b, seed=120)
        self.assertEqual(meta_a["prompts_sha256"], meta_b["prompts_sha256"])
        self.assertEqual(meta_a["total_cases"], 105)

        lines = [json.loads(line) for line in prompts_a.read_text(encoding="utf-8").splitlines() if line.strip()]
        self.assertEqual(len(lines), 105)
        for row in lines:
            self.assertEqual(set(row.keys()), {"eval_id", "prompt"})
            self.assertRegex(row["eval_id"], r"^EV-\d{3}$")

        labels_doc = json.loads(labels_a.read_text(encoding="utf-8"))
        self.assertEqual(labels_doc["prompts_sha256"], meta_a["prompts_sha256"])
        self.assertEqual(len(labels_doc["labels"]), 105)
        # Shuffled order differs from original sequential TC-001..TC-105 order
        case_ids = [row["case_id"] for row in labels_doc["labels"]]
        self.assertNotEqual(case_ids, [f"TC-{i:03d}" for i in range(1, 106)])

        with self.assertRaises(ValueError):
            trigger_eval.export_blind(trigger_eval.DEFAULT_DATASET, prompts_a, prompts_a)

    def test_blind_export_binary_json_mode(self):
        prompts = self.base / "prompts.json"
        labels = self.base / "labels.json"
        trigger_eval.export_blind(
            trigger_eval.DEFAULT_DATASET,
            prompts,
            labels,
            seed=7,
            include_target_skill=True,
            fmt="json",
        )
        doc = json.loads(prompts.read_text(encoding="utf-8"))
        self.assertEqual(doc["mode"], "binary")
        self.assertEqual(len(doc["prompts"]), 105)
        for row in doc["prompts"]:
            self.assertEqual(set(row.keys()), {"eval_id", "target_skill", "prompt"})

    def test_score_routing_perfect_errors_and_tamper_detection(self):
        prompts = self.base / "prompts.jsonl"
        labels = self.base / "labels.json"
        trigger_eval.export_blind(trigger_eval.DEFAULT_DATASET, prompts, labels, seed=42)
        label_rows = json.loads(labels.read_text(encoding="utf-8"))["labels"]

        # 1) Perfect predictions (JSONL)
        perfect_path = self.base / "perfect.jsonl"
        perfect_lines = [
            json.dumps({"eval_id": row["eval_id"], "predicted_skills": row["expected_skills"]}, ensure_ascii=False)
            for row in label_rows
        ]
        perfect_path.write_text("\n".join(perfect_lines) + "\n", encoding="utf-8")

        perfect_report = trigger_eval.score_predictions(labels, perfect_path, prompts_path=prompts)
        ov = perfect_report["overall"]
        self.assertEqual(ov["total"], 105)
        self.assertEqual(ov["fp"], 0)
        self.assertEqual(ov["fn"], 0)
        self.assertEqual(ov["f1"], 1.0)
        self.assertEqual(ov["accuracy"], 1.0)
        self.assertEqual(ov["exact_skill_accuracy"], 1.0)
        self.assertEqual(perfect_report["errors"], [])

        # 2) Intentional FP + FN (JSON object with predictions)
        noisy = []
        fp_injected = False
        fn_injected = False
        for row in label_rows:
            pred_skill = row["expected_skills"][0] if row["expected_skills"] else None
            if not fp_injected and row["skill"] == "dev-council" and row["category"] == "negative":
                pred_skill = "dev-council"
                fp_injected = True
            elif not fn_injected and row["skill"] == "reverse-spec" and row["category"] == "positive":
                pred_skill = "evolve-maintain"
                fn_injected = True
            noisy.append({"eval_id": row["eval_id"], "predicted_skill": pred_skill})

        noisy_path = self.base / "noisy.json"
        noisy_path.write_text(json.dumps({"predictions": noisy}, ensure_ascii=False), encoding="utf-8")
        noisy_report = trigger_eval.score_predictions(labels, noisy_path, prompts_path=prompts)
        self.assertEqual(noisy_report["overall"]["fp"], 1)
        self.assertEqual(noisy_report["overall"]["fn"], 1)
        self.assertEqual(noisy_report["by_skill"]["dev-council"]["fp"], 1)
        self.assertEqual(noisy_report["by_skill"]["reverse-spec"]["fn"], 1)
        self.assertIn("reverse-spec -> evolve-maintain", noisy_report["confusion_pairs"])
        md = trigger_eval.format_score_markdown(noisy_report)
        self.assertIn("주요 스킬 혼동 쌍", md)
        self.assertIn("reverse-spec -> evolve-maintain", md)

        # 3) Prompts SHA-256 tamper detection
        prompts.write_text(prompts.read_text(encoding="utf-8") + "\n", encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "Prompts SHA-256 mismatch"):
            trigger_eval.score_predictions(labels, perfect_path, prompts_path=prompts)

    def test_score_binary_mode_and_validation_guards(self):
        prompts = self.base / "prompts.jsonl"
        labels = self.base / "labels.json"
        trigger_eval.export_blind(trigger_eval.DEFAULT_DATASET, prompts, labels, seed=99, include_target_skill=True)
        label_rows = json.loads(labels.read_text(encoding="utf-8"))["labels"]

        binary_path = self.base / "binary.json"
        binary_preds = [
            {"eval_id": row["eval_id"], "predicted_trigger": row["expected_trigger"]}
            for row in label_rows
        ]
        binary_path.write_text(json.dumps(binary_preds, ensure_ascii=False), encoding="utf-8")
        rep = trigger_eval.score_predictions(labels, binary_path)
        self.assertEqual(rep["mode"], "binary")
        self.assertEqual(rep["overall"]["f1"], 1.0)
        self.assertIsNone(rep["overall"]["exact_skill_accuracy"])

        # Missing case rejected unless allow_partial=True
        partial_path = self.base / "partial.json"
        partial_path.write_text(json.dumps(binary_preds[:-1], ensure_ascii=False), encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "Missing predictions"):
            trigger_eval.score_predictions(labels, partial_path)
        partial_rep = trigger_eval.score_predictions(labels, partial_path, allow_partial=True)
        self.assertEqual(partial_rep["overall"]["total"], 104)
        self.assertEqual(partial_rep["overall"]["missing_predictions"], 1)

        # Duplicate eval_id rejected
        dup_path = self.base / "dup.json"
        dup_path.write_text(json.dumps([binary_preds[0], binary_preds[0]], ensure_ascii=False), encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "Duplicate prediction"):
            trigger_eval.score_predictions(labels, dup_path, allow_partial=True)

        # Unknown skill rejected
        bad_skill = self.base / "bad_skill.json"
        bad_skill.write_text(
            json.dumps([{"eval_id": label_rows[0]["eval_id"], "predicted_skill": "unknown-skill"}]),
            encoding="utf-8",
        )
        with self.assertRaisesRegex(ValueError, "Unknown predicted skill"):
            trigger_eval.score_predictions(labels, bad_skill, allow_partial=True)

        # Non-boolean trigger rejected
        bad_bool = self.base / "bad_bool.json"
        bad_bool.write_text(
            json.dumps([{"eval_id": label_rows[0]["eval_id"], "predicted_trigger": "yes"}]),
            encoding="utf-8",
        )
        with self.assertRaisesRegex(ValueError, "must be a boolean"):
            trigger_eval.score_predictions(labels, bad_bool, allow_partial=True)

        # Conflicting eval_id and case_id rejected
        conflict_ids = self.base / "conflict_ids.json"
        conflict_ids.write_text(
            json.dumps([{
                "eval_id": label_rows[0]["eval_id"],
                "case_id": label_rows[1]["case_id"],
                "predicted_trigger": True,
            }]),
            encoding="utf-8",
        )
        with self.assertRaisesRegex(ValueError, "conflicts with case_id"):
            trigger_eval.score_predictions(labels, conflict_ids, allow_partial=True)

    def test_trigger_eval_cli_end_to_end(self):
        script = ROOT / "tools" / "trigger_eval.py"
        val_proc = _run_py(script, "validate", "--json")
        self.assertEqual(val_proc.returncode, 0, msg=val_proc.stderr)
        self.assertTrue(json.loads(val_proc.stdout)["ok"])

        prompts = self.base / "cli_prompts.jsonl"
        labels = self.base / "cli_labels.json"
        exp_proc = _run_py(script, "export", "--prompts", str(prompts), "--labels", str(labels))
        self.assertEqual(exp_proc.returncode, 0, msg=exp_proc.stderr)

        label_rows = json.loads(labels.read_text(encoding="utf-8"))["labels"]
        preds = self.base / "cli_preds.jsonl"
        preds.write_text(
            "\n".join(
                json.dumps({"eval_id": r["eval_id"], "predicted_skills": r["expected_skills"]}, ensure_ascii=False)
                for r in label_rows
            )
            + "\n",
            encoding="utf-8",
        )
        out_json = self.base / "report.json"
        out_md = self.base / "report.md"
        score_proc = _run_py(
            script,
            "score",
            "--labels",
            str(labels),
            "--predictions",
            str(preds),
            "--prompts",
            str(prompts),
            "--min-f1",
            "0.95",
            "--max-fp",
            "0",
            "--out-json",
            str(out_json),
            "--out-md",
            str(out_md),
        )
        self.assertEqual(score_proc.returncode, 0, msg=score_proc.stderr)
        self.assertTrue(out_json.is_file())
        self.assertTrue(out_md.is_file())

        # Force threshold failure (all false -> recall 0, F1 0 -> exit 1)
        all_none = self.base / "all_none.jsonl"
        all_none.write_text(
            "\n".join(json.dumps({"eval_id": r["eval_id"], "predicted_skill": None}) for r in label_rows) + "\n",
            encoding="utf-8",
        )
        fail_proc = _run_py(script, "score", "--labels", str(labels), "--predictions", str(all_none), "--min-f1", "0.5")
        self.assertEqual(fail_proc.returncode, 1)


class DeliveryGitAndZipTests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.base = Path(tmp.name)

    def test_check_disk_passes_on_eval_workspace(self):
        report = delivery_check.collect_required_files(ROOT)
        self.assertTrue(report["ok"], msg=json.dumps(report, ensure_ascii=False, indent=2))
        self.assertIn("EVALUATION.md", report["required_files"])
        self.assertIn("tools/trigger_eval.py", report["required_files"])
        self.assertIn("tools/trigger_cases.json", report["required_files"])
        self.assertIn("tools/delivery_check.py", report["required_files"])
        self.assertIn("tests/test_delivery.py", report["required_files"])

    def test_check_git_clean_untracked_deleted_and_forbidden(self):
        repo = self.base / "repo"
        _copy_repo_snapshot(repo)
        _init_git_repo(repo)

        clean = delivery_check.check_git(repo)
        self.assertTrue(clean["ok"], msg=clean)
        self.assertEqual(clean["untracked_required"], [])
        self.assertEqual(clean["deleted_but_tracked"], [])
        self.assertEqual(clean["forbidden_tracked"], [])

        # 1) Simulate newly added skill reference + untracked test_skills.py
        extra_ref = repo / "skills" / "independent-review" / "references" / "extra-check.md"
        extra_ref.write_text("# Extra Check\n", encoding="utf-8")
        subprocess.run(["git", "rm", "--cached", "tests/test_skills.py"], cwd=str(repo), check=True, capture_output=True)

        untracked_report = delivery_check.check_git(repo)
        self.assertFalse(untracked_report["ok"])
        self.assertIn("skills/independent-review/references/extra-check.md", untracked_report["untracked_required"])
        self.assertIn("tests/test_skills.py", untracked_report["untracked_required"])

        # Re-add both so clean again
        subprocess.run(["git", "add", "-A"], cwd=str(repo), check=True, capture_output=True)
        self.assertTrue(delivery_check.check_git(repo)["ok"])

        # 2) Simulate deleted tracked file on disk
        (repo / "install.sh").unlink()
        deleted_report = delivery_check.check_git(repo)
        self.assertFalse(deleted_report["ok"])
        self.assertIn("install.sh", deleted_report["deleted_but_tracked"])
        self.assertIn("install.sh", deleted_report["missing_on_disk"])
        subprocess.run(["git", "checkout", "--", "install.sh"], cwd=str(repo), check=True, capture_output=True)

        # 3) Simulate accidentally tracked secret file
        (repo / ".env").write_text("SECRET=1\n", encoding="utf-8")
        subprocess.run(["git", "add", "-f", ".env"], cwd=str(repo), check=True, capture_output=True)
        forbid_report = delivery_check.check_git(repo)
        self.assertFalse(forbid_report["ok"])
        self.assertTrue(any(item["path"] == ".env" for item in forbid_report["forbidden_tracked"]))

    def test_check_git_non_git_dir_fails_cleanly(self):
        non_git = self.base / "plain"
        _copy_repo_snapshot(non_git)
        with self.assertRaisesRegex(ValueError, "Cannot read git tracked files"):
            delivery_check.check_git(non_git)

    def test_pack_dry_run_and_check_zip_flat_wrapped_and_reproducible(self):
        flat_a = self.base / "flat_a.zip"
        flat_b = self.base / "flat_b.zip"
        sums = self.base / "SHA256SUMS.txt"
        wrapped = self.base / "wrapped.zip"

        res_a = delivery_check.pack_dry_run(ROOT, flat_a, sha256sums_out=sums)
        res_b = delivery_check.pack_dry_run(ROOT, flat_b)
        self.assertTrue(res_a["ok"], msg=res_a)
        self.assertEqual(res_a["zip_sha256"], res_b["zip_sha256"])

        res_wrap = delivery_check.pack_dry_run(ROOT, wrapped, prefix="my-dev-skills-1.2.0")
        self.assertTrue(res_wrap["ok"], msg=res_wrap)
        self.assertEqual(res_wrap["verification"]["wrapper_prefix"], "my-dev-skills-1.2.0/")

        # Tampered checksum fails
        sums.write_text("0" * 64 + f"  {flat_a.name}\n", encoding="utf-8")
        tampered = delivery_check.check_zip(flat_a, repo_root=ROOT, sha256sums_path=sums)
        self.assertFalse(tampered["ok"])
        self.assertTrue(tampered["checksum_errors"])

    def test_pack_from_git_catches_untracked_required_files(self):
        repo = self.base / "git_release"
        _copy_repo_snapshot(repo)
        _init_git_repo(repo)
        # Unstage a required asset and a required test (exact release-omission hazard)
        subprocess.run(
            ["git", "rm", "--cached", "skills/build-verify/assets/plan-template.md", "tests/test_skills.py"],
            cwd=str(repo),
            check=True,
            capture_output=True,
        )
        out_zip = self.base / "from_git.zip"
        res = delivery_check.pack_dry_run(repo, out_zip, from_git=True)
        self.assertFalse(res["ok"])
        ver = res["verification"]
        self.assertIn("skills/build-verify/assets/plan-template.md", ver["missing_required"])
        self.assertIn("tests/test_skills.py", ver["missing_required"])
        self.assertIn("skills/build-verify/assets", ver["empty_resource_dirs"])
        self.assertTrue(any(b["target"] == "assets/plan-template.md" for b in ver["broken_links"]))

    def test_check_zip_detects_drift_forbidden_unsafe_and_duplicates(self):
        good_zip = self.base / "good.zip"
        delivery_check.pack_dry_run(ROOT, good_zip)

        # Build mutated ZIP with drift, forbidden files, empty legacy resources dir, duplicate, traversal, symlink
        bad_zip = self.base / "bad.zip"
        with zipfile.ZipFile(good_zip, "r") as src, zipfile.ZipFile(bad_zip, "w", zipfile.ZIP_DEFLATED) as dst:
            for info in src.infolist():
                data = src.read(info)
                if info.filename == "skills/dev-council/scripts/council.py":
                    continue  # missing required script
                if info.filename == "VERSION":
                    data = b"9.9.9\n"  # content drift + version mismatch
                dst.writestr(info, data)
            # Duplicate entry (intentionally triggers zipfile UserWarning)
            with warnings.catch_warnings():
                warnings.simplefilter("ignore", UserWarning)
                dst.writestr("README.md", b"duplicate")
            # Forbidden secret / git / cache / legacy resources
            dst.writestr(".env", b"API_KEY=leak\n")
            dst.writestr(".git/config", b"[core]\n")
            dst.writestr("skills/dev-council/__pycache__/council.cpython-311.pyc", b"\x00")
            dst.writestr("skills/project-memory/resources/", b"")
            # Unsafe traversal entry
            dst.writestr("../escape.txt", b"nope")
            # Unsafe symlink entry
            sym = zipfile.ZipInfo("skills/dev-council/symlink_bad")
            sym.external_attr = (stat.S_IFLNK | 0o777) << 16
            dst.writestr(sym, b"/etc/passwd")

        report = delivery_check.check_zip(bad_zip, repo_root=ROOT)
        self.assertFalse(report["ok"])
        self.assertIn("skills/dev-council/scripts/council.py", report["missing_required"])
        self.assertIn("VERSION", report["content_mismatches"])
        self.assertTrue(report["version_errors"])
        self.assertIn("README.md", report["duplicate_entries"])

        forbidden_paths = {item["path"] for item in report["forbidden_entries"]}
        self.assertIn(".env", forbidden_paths)
        self.assertIn(".git/config", forbidden_paths)
        self.assertIn("skills/dev-council/__pycache__/council.cpython-311.pyc", forbidden_paths)
        self.assertIn("skills/project-memory/resources", forbidden_paths)

        unsafe_entries = {item["entry"] for item in report["unsafe_paths"]}
        self.assertIn("../escape.txt", unsafe_entries)
        self.assertIn("skills/dev-council/symlink_bad", unsafe_entries)

    def test_check_zip_rejects_windows_case_collision(self):
        good_zip = self.base / "good_case.zip"
        delivery_check.pack_dry_run(ROOT, good_zip)
        collide_zip = self.base / "collide.zip"
        with zipfile.ZipFile(good_zip, "r") as src, zipfile.ZipFile(collide_zip, "w", zipfile.ZIP_DEFLATED) as dst:
            for info in src.infolist():
                dst.writestr(info, src.read(info))
            dst.writestr("INSTALL.PY", b"# shadow copy\n")
        report = delivery_check.check_zip(collide_zip, repo_root=ROOT)
        self.assertFalse(report["ok"])
        self.assertIn("INSTALL.PY", report["duplicate_entries"])

    def test_delivery_check_cli_exit_codes(self):
        script = ROOT / "tools" / "delivery_check.py"

        disk_proc = _run_py(script, "check-disk", "--repo", str(ROOT), "--json")
        self.assertEqual(disk_proc.returncode, 0, msg=disk_proc.stderr)
        self.assertTrue(json.loads(disk_proc.stdout)["ok"])

        out_zip = self.base / "cli_out.zip"
        sums = self.base / "SHA256SUMS.txt"
        pack_proc = _run_py(
            script,
            "pack-dry-run",
            "--repo",
            str(ROOT),
            "--out",
            str(out_zip),
            "--sha256sums",
            str(sums),
            "--json",
        )
        self.assertEqual(pack_proc.returncode, 0, msg=pack_proc.stderr)

        audit_repo = self.base / "audit_repo"
        _copy_repo_snapshot(audit_repo)
        _init_git_repo(audit_repo)
        audit_zip = self.base / "audit_out.zip"
        audit_sums = self.base / "audit_SHA256SUMS.txt"
        pack_git = _run_py(
            script,
            "pack-dry-run",
            "--repo",
            str(audit_repo),
            "--out",
            str(audit_zip),
            "--sha256sums",
            str(audit_sums),
            "--from-git",
            "--json",
        )
        self.assertEqual(pack_git.returncode, 0, msg=pack_git.stderr + pack_git.stdout)

        audit_proc = _run_py(
            script,
            "audit-all",
            "--repo",
            str(audit_repo),
            "--zip",
            str(audit_zip),
            "--sha256sums",
            str(audit_sums),
            "--json",
        )
        self.assertEqual(audit_proc.returncode, 0, msg=audit_proc.stderr + audit_proc.stdout)
        audit_data = json.loads(audit_proc.stdout)
        self.assertTrue(audit_data["ok"])
        self.assertTrue(audit_data["git"]["ok"])
        self.assertTrue(audit_data["zip"]["ok"])

        # check-git on non-git dir returns exit code 2
        non_git = self.base / "no_git_cli"
        _copy_repo_snapshot(non_git)
        git_err = _run_py(script, "check-git", "--repo", str(non_git))
        self.assertEqual(git_err.returncode, 2)


if __name__ == "__main__":
    unittest.main()
