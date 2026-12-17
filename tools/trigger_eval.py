"""Offline trigger evaluation tool for My Dev Skills (Python 3.11+ stdlib).

Supports:
- Validating the 105-case Korean trigger dataset (7 skills x 5 positive/negative/boundary).
- Blind export separating prompts from ground-truth labels with SHA-256 binding.
- Scoring model prediction files (JSON or JSONL) in routing or binary mode.
"""
from __future__ import annotations

import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import random
import re
import sys
from typing import Any

SKILLS = (
    "dev-council",
    "reverse-spec",
    "build-verify",
    "evolve-maintain",
    "independent-review",
    "project-memory",
    "self-improvement",
)
SKILL_SET = frozenset(SKILLS)
CATEGORIES = ("positive", "negative", "boundary")
CATEGORY_SET = frozenset(CATEGORIES)
EXPECTED_PER_CATEGORY = 5
EXPECTED_TOTAL = len(SKILLS) * len(CATEGORIES) * EXPECTED_PER_CATEGORY

DEFAULT_DATASET = Path(__file__).resolve().parent / "trigger_cases.json"
HANGUL_RE = re.compile(r"[\uac00-\ud7a3]")
TOKEN_RE = re.compile(r"[0-9a-zA-Z\uac00-\ud7a3]+")
NORM_STRIP_RE = re.compile(r"[\s`\"'.,!?;:()\[\]{}/\\\-_·]+")
DEV_COUNCIL_EXPLICIT_RE = re.compile(r"(?:dev-council|my\s+dev\s+skills)", re.IGNORECASE)
NONE_TOKENS = frozenset({"", "none", "null", "n/a"})


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: Path) -> str:
    return sha256_bytes(path.read_bytes())


def load_dataset(path: Path = DEFAULT_DATASET) -> tuple[dict[str, Any], str]:
    raw = path.read_bytes()
    digest = sha256_bytes(raw)
    try:
        data = json.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise ValueError(f"Invalid dataset JSON ({path}): {exc}") from exc
    if not isinstance(data, dict):
        raise ValueError("Dataset root must be a JSON object")
    return data, digest


def _normalize_prompt(text: str) -> str:
    return NORM_STRIP_RE.sub("", text.strip().lower())


def _prompt_tokens(text: str) -> set[str]:
    return set(TOKEN_RE.findall(text.lower()))


def _jaccard(a: set[str], b: set[str]) -> float:
    if not a and not b:
        return 1.0
    union = a | b
    return len(a & b) / len(union) if union else 0.0


def validate_dataset(data: dict[str, Any], *, max_jaccard: float = 0.65) -> dict[str, Any]:
    errors: list[str] = []
    if data.get("skills") != list(SKILLS):
        errors.append(f"skills must match {list(SKILLS)}")
    if data.get("categories") != list(CATEGORIES):
        errors.append(f"categories must match {list(CATEGORIES)}")

    cases = data.get("cases")
    if not isinstance(cases, list):
        return {"ok": False, "total_cases": 0, "errors": [*errors, "cases must be a list"]}

    if len(cases) != EXPECTED_TOTAL:
        errors.append(f"Expected {EXPECTED_TOTAL} cases, got {len(cases)}")

    seen_ids: set[str] = set()
    seen_exact: set[str] = set()
    seen_norm: set[str] = set()
    counts_by_skill: dict[str, Counter[str]] = {s: Counter() for s in SKILLS}
    counts_by_category: Counter[str] = Counter()
    token_sets: list[tuple[str, set[str]]] = []

    for idx, item in enumerate(cases):
        if not isinstance(item, dict):
            errors.append(f"cases[{idx}] must be an object")
            continue
        case_id = item.get("case_id")
        skill = item.get("skill")
        category = item.get("category")
        expected_trigger = item.get("expected_trigger")
        expected_skills = item.get("expected_skills")
        prompt = item.get("prompt")
        rationale = item.get("rationale")

        if not isinstance(case_id, str) or not case_id.strip():
            errors.append(f"cases[{idx}]: missing non-empty case_id")
        elif case_id in seen_ids:
            errors.append(f"Duplicate case_id: {case_id}")
        else:
            seen_ids.add(case_id)

        if skill not in SKILL_SET:
            errors.append(f"{case_id}: unknown skill {skill!r}")
        if category not in CATEGORY_SET:
            errors.append(f"{case_id}: unknown category {category!r}")
        if skill in SKILL_SET and category in CATEGORY_SET:
            counts_by_skill[skill][category] += 1
            counts_by_category[category] += 1

        if not isinstance(expected_trigger, bool):
            errors.append(f"{case_id}: expected_trigger must be bool")

        if not isinstance(expected_skills, list) or not all(
            isinstance(s, str) and s in SKILL_SET for s in expected_skills
        ):
            errors.append(f"{case_id}: expected_skills must be a list of valid skills")
        elif isinstance(expected_trigger, bool) and skill in SKILL_SET:
            if category == "positive" and not expected_trigger:
                errors.append(f"{case_id}: positive case must have expected_trigger=true")
            if category == "negative" and expected_trigger:
                errors.append(f"{case_id}: negative case must have expected_trigger=false")
            if expected_trigger and skill not in expected_skills:
                errors.append(f"{case_id}: expected_trigger=true requires {skill} in expected_skills")
            if not expected_trigger and skill in expected_skills:
                errors.append(f"{case_id}: expected_trigger=false forbids {skill} in expected_skills")

        if not isinstance(prompt, str) or len(prompt.strip()) < 15:
            errors.append(f"{case_id}: prompt must be at least 15 chars")
        else:
            stripped = prompt.strip()
            if not HANGUL_RE.search(stripped):
                errors.append(f"{case_id}: prompt must contain Korean Hangul")
            if stripped in seen_exact:
                errors.append(f"{case_id}: duplicate exact prompt")
            seen_exact.add(stripped)
            norm = _normalize_prompt(stripped)
            if norm in seen_norm:
                errors.append(f"{case_id}: duplicate normalized prompt")
            seen_norm.add(norm)
            token_sets.append((str(case_id), _prompt_tokens(stripped)))

            if skill == "dev-council" and category == "positive":
                if not DEV_COUNCIL_EXPLICIT_RE.search(stripped):
                    errors.append(
                        f"{case_id}: dev-council positive prompt must explicitly name dev-council or My Dev Skills"
                    )

        if not isinstance(rationale, str) or len(rationale.strip()) < 10 or not HANGUL_RE.search(rationale):
            errors.append(f"{case_id}: rationale must be a Korean explanation (>=10 chars)")

    for skill in SKILLS:
        for category in CATEGORIES:
            actual = counts_by_skill[skill][category]
            if actual != EXPECTED_PER_CATEGORY:
                errors.append(
                    f"Skill {skill!r} category {category!r}: expected {EXPECTED_PER_CATEGORY}, got {actual}"
                )

    max_observed = 0.0
    most_similar_pair: tuple[str, str] | None = None
    for i in range(len(token_sets)):
        id_a, tok_a = token_sets[i]
        for j in range(i + 1, len(token_sets)):
            id_b, tok_b = token_sets[j]
            sim = _jaccard(tok_a, tok_b)
            if sim > max_observed:
                max_observed = sim
                most_similar_pair = (id_a, id_b)
            if sim >= max_jaccard:
                errors.append(
                    f"Near-duplicate prompts {id_a} and {id_b} (Jaccard={sim:.3f} >= {max_jaccard})"
                )

    return {
        "ok": not errors,
        "total_cases": len(cases),
        "counts_by_skill": {s: dict(counts_by_skill[s]) for s in SKILLS},
        "counts_by_category": dict(counts_by_category),
        "max_observed_jaccard": round(max_observed, 4),
        "most_similar_pair": list(most_similar_pair) if most_similar_pair else None,
        "errors": errors,
    }


def export_blind(
    dataset_path: Path,
    prompts_out: Path,
    labels_out: Path,
    *,
    seed: int | None = 120,
    include_target_skill: bool = False,
    fmt: str = "jsonl",
) -> dict[str, Any]:
    if fmt not in ("jsonl", "json"):
        raise ValueError(f"Unsupported prompt export format: {fmt}")
    if prompts_out.resolve() == labels_out.resolve():
        raise ValueError("prompts_out and labels_out must be separate files")

    data, dataset_sha = load_dataset(dataset_path)
    validation = validate_dataset(data)
    if not validation["ok"]:
        raise ValueError("Dataset validation failed: " + "; ".join(validation["errors"][:5]))

    ordered = list(data["cases"])
    if seed is not None:
        random.Random(seed).shuffle(ordered)

    prompt_rows: list[dict[str, Any]] = []
    label_rows: list[dict[str, Any]] = []
    for idx, case in enumerate(ordered, start=1):
        eval_id = f"EV-{idx:03d}"
        prompt_row: dict[str, Any] = {"eval_id": eval_id, "prompt": case["prompt"]}
        if include_target_skill:
            prompt_row["target_skill"] = case["skill"]
        prompt_rows.append(prompt_row)

        label_rows.append(
            {
                "eval_id": eval_id,
                "case_id": case["case_id"],
                "skill": case["skill"],
                "category": case["category"],
                "expected_trigger": case["expected_trigger"],
                "expected_skills": list(case["expected_skills"]),
                "confusable_with": case.get("confusable_with"),
                "rationale": case["rationale"],
            }
        )

    prompts_out.parent.mkdir(parents=True, exist_ok=True)
    labels_out.parent.mkdir(parents=True, exist_ok=True)

    if fmt == "jsonl":
        prompt_text = "\n".join(json.dumps(row, ensure_ascii=False) for row in prompt_rows) + "\n"
    else:
        prompt_text = json.dumps(
            {
                "schema_version": data.get("schema_version", "1.0.0"),
                "mode": "binary" if include_target_skill else "routing",
                "prompts": prompt_rows,
            },
            ensure_ascii=False,
            indent=2,
        ) + "\n"

    prompt_bytes = prompt_text.encode("utf-8")
    prompts_out.write_bytes(prompt_bytes)
    prompts_sha = sha256_bytes(prompt_bytes)

    label_payload = {
        "schema_version": data.get("schema_version", "1.0.0"),
        "bundle_version": data.get("bundle_version", "1.2.0"),
        "dataset_sha256": dataset_sha,
        "prompts_sha256": prompts_sha,
        "prompt_format": fmt,
        "seed": seed,
        "include_target_skill": include_target_skill,
        "total_cases": len(label_rows),
        "labels": label_rows,
    }
    label_bytes = (json.dumps(label_payload, ensure_ascii=False, indent=2) + "\n").encode("utf-8")
    labels_out.write_bytes(label_bytes)
    labels_sha = sha256_bytes(label_bytes)

    return {
        "dataset_sha256": dataset_sha,
        "prompts_path": str(prompts_out),
        "prompts_sha256": prompts_sha,
        "labels_path": str(labels_out),
        "labels_sha256": labels_sha,
        "total_cases": len(label_rows),
        "seed": seed,
        "include_target_skill": include_target_skill,
        "format": fmt,
    }


def _load_labels(path: Path) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    raw = path.read_bytes()
    file_sha = sha256_bytes(raw)
    try:
        data = json.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise ValueError(f"Invalid labels JSON ({path}): {exc}") from exc
    if not isinstance(data, dict):
        raise ValueError("Labels file must be a JSON object")

    if isinstance(data.get("labels"), list):
        rows = data["labels"]
        meta = {k: v for k, v in data.items() if k != "labels"}
    elif isinstance(data.get("cases"), list):
        rows = data["cases"]
        meta = {"dataset_sha256": file_sha, "bundle_version": data.get("bundle_version")}
    else:
        raise ValueError("Labels JSON must contain a 'labels' or 'cases' list")

    meta["labels_file_sha256"] = file_sha
    return rows, meta


def load_predictions(path: Path) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    raw_text = path.read_text(encoding="utf-8")
    stripped = raw_text.strip()
    if not stripped:
        raise ValueError(f"Predictions file is empty: {path}")

    if path.suffix.lower() == ".jsonl" or (not stripped.startswith("[") and "\n" in stripped and not _is_json_object(stripped)):
        rows: list[dict[str, Any]] = []
        for lineno, line in enumerate(raw_text.splitlines(), start=1):
            text = line.strip()
            if not text:
                continue
            try:
                obj = json.loads(text)
            except json.JSONDecodeError as exc:
                raise ValueError(f"Invalid JSONL at {path}:{lineno}: {exc}") from exc
            if not isinstance(obj, dict):
                raise ValueError(f"Prediction at {path}:{lineno} must be a JSON object")
            rows.append(obj)
        return rows, {}

    try:
        parsed = json.loads(stripped)
    except json.JSONDecodeError as exc:
        raise ValueError(f"Invalid predictions JSON ({path}): {exc}") from exc

    if isinstance(parsed, list):
        if not all(isinstance(item, dict) for item in parsed):
            raise ValueError("Every prediction item must be a JSON object")
        return parsed, {}
    if isinstance(parsed, dict) and isinstance(parsed.get("predictions"), list):
        preds = parsed["predictions"]
        if not all(isinstance(item, dict) for item in preds):
            raise ValueError("Every prediction item must be a JSON object")
        meta = {k: v for k, v in parsed.items() if k != "predictions"}
        return preds, meta
    raise ValueError("Predictions JSON must be a list of objects or {'predictions': [...]}")


def _is_json_object(text: str) -> bool:
    if not text.startswith("{"):
        return False
    try:
        return isinstance(json.loads(text), dict)
    except json.JSONDecodeError:
        return False


def _parse_prediction_row(row: dict[str, Any], target_skill: str) -> tuple[bool, list[str] | None, str]:
    has_skills = "predicted_skills" in row or "predicted_skill" in row
    has_binary = "predicted_trigger" in row or "triggered" in row

    if has_skills and has_binary:
        raise ValueError("Prediction row must specify either skill routing or binary trigger, not both")
    if not has_skills and not has_binary:
        raise ValueError(
            "Prediction row must contain 'predicted_skills', 'predicted_skill', 'predicted_trigger', or 'triggered'"
        )

    if has_skills:
        if "predicted_skills" in row:
            raw_list = row["predicted_skills"]
            if raw_list is None:
                skills: list[str] = []
            elif isinstance(raw_list, list):
                skills = []
                for entry in raw_list:
                    if not isinstance(entry, str):
                        raise ValueError(f"predicted_skills entries must be strings, got {entry!r}")
                    norm = entry.strip()
                    if norm.lower() in NONE_TOKENS:
                        continue
                    if norm not in SKILL_SET:
                        raise ValueError(f"Unknown predicted skill: {norm!r}")
                    if norm not in skills:
                        skills.append(norm)
            else:
                raise ValueError("predicted_skills must be a list or null")
        else:
            raw_single = row["predicted_skill"]
            if raw_single is None:
                skills = []
            elif isinstance(raw_single, str):
                norm = raw_single.strip()
                if norm.lower() in NONE_TOKENS:
                    skills = []
                elif norm in SKILL_SET:
                    skills = [norm]
                else:
                    raise ValueError(f"Unknown predicted skill: {norm!r}")
            else:
                raise ValueError("predicted_skill must be a string or null")
        return (target_skill in skills), skills, "routing"

    raw_bool = row["predicted_trigger"] if "predicted_trigger" in row else row["triggered"]
    if not isinstance(raw_bool, bool):
        raise ValueError(f"predicted_trigger/triggered must be a boolean, got {raw_bool!r}")
    return raw_bool, None, "binary"


def _compute_metrics(tp: int, fp: int, tn: int, fn: int) -> dict[str, Any]:
    total = tp + fp + tn + fn
    precision = tp / (tp + fp) if (tp + fp) else 1.0
    recall = tp / (tp + fn) if (tp + fn) else 1.0
    f1 = (2 * precision * recall / (precision + recall)) if (precision + recall) else 0.0
    accuracy = (tp + tn) / total if total else 0.0
    fpr = fp / (fp + tn) if (fp + tn) else 0.0
    fnr = fn / (fn + tp) if (fn + tp) else 0.0
    return {
        "total": total,
        "tp": tp,
        "fp": fp,
        "tn": tn,
        "fn": fn,
        "accuracy": round(accuracy, 4),
        "precision": round(precision, 4),
        "recall": round(recall, 4),
        "f1": round(f1, 4),
        "fpr": round(fpr, 4),
        "fnr": round(fnr, 4),
    }


def score_predictions(
    labels_path: Path,
    predictions_path: Path,
    *,
    prompts_path: Path | None = None,
    allow_partial: bool = False,
) -> dict[str, Any]:
    label_rows, label_meta = _load_labels(labels_path)
    pred_rows, pred_meta = load_predictions(predictions_path)

    if prompts_path is not None:
        expected_prompt_sha = label_meta.get("prompts_sha256")
        actual_prompt_sha = sha256_file(prompts_path)
        if expected_prompt_sha and actual_prompt_sha != expected_prompt_sha:
            raise ValueError(
                f"Prompts SHA-256 mismatch: expected {expected_prompt_sha}, got {actual_prompt_sha}"
            )

    for key in ("prompts_sha256", "dataset_sha256"):
        if key in pred_meta and key in label_meta and pred_meta[key] != label_meta[key]:
            raise ValueError(f"Prediction metadata {key} mismatch: {pred_meta[key]} != {label_meta[key]}")

    by_eval_id: dict[str, dict[str, Any]] = {}
    by_case_id: dict[str, dict[str, Any]] = {}
    for row in label_rows:
        if "eval_id" in row:
            by_eval_id[row["eval_id"]] = row
        if "case_id" in row:
            by_case_id[row["case_id"]] = row

    matched: dict[str, tuple[dict[str, Any], dict[str, Any]]] = {}
    for idx, pred in enumerate(pred_rows):
        eval_id = pred.get("eval_id")
        case_id = pred.get("case_id")
        label = None
        if eval_id is not None and case_id is not None:
            if not isinstance(eval_id, str) or eval_id not in by_eval_id:
                raise ValueError(f"predictions[{idx}]: unknown eval_id {eval_id!r}")
            if not isinstance(case_id, str) or case_id not in by_case_id:
                raise ValueError(f"predictions[{idx}]: unknown case_id {case_id!r}")
            if by_eval_id[eval_id] is not by_case_id[case_id]:
                raise ValueError(f"predictions[{idx}]: eval_id {eval_id!r} conflicts with case_id {case_id!r}")
            label = by_eval_id[eval_id]
        elif eval_id is not None:
            if not isinstance(eval_id, str) or eval_id not in by_eval_id:
                raise ValueError(f"predictions[{idx}]: unknown eval_id {eval_id!r}")
            label = by_eval_id[eval_id]
        elif case_id is not None:
            if not isinstance(case_id, str) or case_id not in by_case_id:
                raise ValueError(f"predictions[{idx}]: unknown case_id {case_id!r}")
            label = by_case_id[case_id]
        else:
            raise ValueError(f"predictions[{idx}]: missing 'eval_id' or 'case_id'")

        canonical_key = label.get("eval_id") or label["case_id"]
        if canonical_key in matched:
            raise ValueError(f"Duplicate prediction for {canonical_key}")
        matched[canonical_key] = (label, pred)

    missing_keys = [
        (row.get("eval_id") or row["case_id"])
        for row in label_rows
        if (row.get("eval_id") or row["case_id"]) not in matched
    ]
    if missing_keys and not allow_partial:
        preview = ", ".join(missing_keys[:5])
        raise ValueError(f"Missing predictions for {len(missing_keys)} case(s): {preview}")

    overall_counts = Counter()
    skill_counts: dict[str, Counter[str]] = {s: Counter() for s in SKILLS}
    skill_cat_correct: dict[str, Counter[str]] = {s: Counter() for s in SKILLS}
    skill_cat_total: dict[str, Counter[str]] = {s: Counter() for s in SKILLS}
    cat_counts: dict[str, Counter[str]] = {c: Counter() for c in CATEGORIES}
    confusion_pairs: Counter[str] = Counter()
    errors: list[dict[str, Any]] = []
    modes_seen: set[str] = set()
    exact_hits = 0
    exact_total = 0

    for label in label_rows:
        canonical_key = label.get("eval_id") or label["case_id"]
        if canonical_key not in matched:
            continue
        _, pred = matched[canonical_key]
        skill = label["skill"]
        category = label["category"]
        expected_trigger = bool(label["expected_trigger"])
        expected_skills = list(label["expected_skills"])

        try:
            pred_trigger, pred_skills, mode = _parse_prediction_row(pred, skill)
        except ValueError as exc:
            raise ValueError(f"{canonical_key}: {exc}") from exc
        modes_seen.add(mode)

        if expected_trigger and pred_trigger:
            outcome = "tp"
        elif not expected_trigger and pred_trigger:
            outcome = "fp"
        elif not expected_trigger and not pred_trigger:
            outcome = "tn"
        else:
            outcome = "fn"

        overall_counts[outcome] += 1
        skill_counts[skill][outcome] += 1
        cat_counts[category][outcome] += 1
        skill_cat_total[skill][category] += 1
        if outcome in ("tp", "tn"):
            skill_cat_correct[skill][category] += 1

        exact_match: bool | None = None
        if pred_skills is not None:
            exact_total += 1
            exact_match = set(pred_skills) == set(expected_skills)
            if exact_match:
                exact_hits += 1
            else:
                exp_label = "+".join(sorted(expected_skills)) if expected_skills else "none"
                pred_label = "+".join(sorted(pred_skills)) if pred_skills else "none"
                confusion_pairs[f"{exp_label} -> {pred_label}"] += 1

        if outcome in ("fp", "fn") or (exact_match is False):
            errors.append(
                {
                    "eval_id": label.get("eval_id"),
                    "case_id": label.get("case_id"),
                    "skill": skill,
                    "category": category,
                    "outcome": outcome.upper(),
                    "expected_trigger": expected_trigger,
                    "predicted_trigger": pred_trigger,
                    "expected_skills": expected_skills,
                    "predicted_skills": pred_skills,
                    "exact_skill_match": exact_match,
                    "rationale": label.get("rationale", ""),
                }
            )

    overall = _compute_metrics(
        overall_counts["tp"],
        overall_counts["fp"],
        overall_counts["tn"],
        overall_counts["fn"],
    )
    overall["total_labels"] = len(label_rows)
    overall["missing_predictions"] = len(missing_keys)
    overall["exact_skill_accuracy"] = round(exact_hits / exact_total, 4) if exact_total else None

    by_skill: dict[str, Any] = {}
    for skill in SKILLS:
        c = skill_counts[skill]
        metrics = _compute_metrics(c["tp"], c["fp"], c["tn"], c["fn"])
        for cat in CATEGORIES:
            tot = skill_cat_total[skill][cat]
            metrics[f"{cat}_accuracy"] = round(skill_cat_correct[skill][cat] / tot, 4) if tot else None
        by_skill[skill] = metrics

    by_category: dict[str, Any] = {}
    for cat in CATEGORIES:
        c = cat_counts[cat]
        by_category[cat] = _compute_metrics(c["tp"], c["fp"], c["tn"], c["fn"])

    return {
        "mode": "+".join(sorted(modes_seen)) if modes_seen else "none",
        "dataset_sha256": label_meta.get("dataset_sha256"),
        "prompts_sha256": label_meta.get("prompts_sha256"),
        "predictions_sha256": sha256_file(predictions_path),
        "overall": overall,
        "by_skill": by_skill,
        "by_category": by_category,
        "confusion_pairs": dict(confusion_pairs.most_common()),
        "errors": errors,
    }


def format_score_markdown(report: dict[str, Any]) -> str:
    ov = report["overall"]
    lines = [
        "# 트리거 평가 채점 결과",
        "",
        f"- **평가 모드:** `{report['mode']}`",
        f"- **데이터셋 SHA-256:** `{report.get('dataset_sha256') or '미확인'}`",
        f"- **예측 파일 SHA-256:** `{report.get('predictions_sha256')}`",
        f"- **채점 문항:** {ov['total']} / {ov['total_labels']} (누락 {ov['missing_predictions']})",
        f"- **전체 지표:** Accuracy `{ov['accuracy']:.4f}` · Precision `{ov['precision']:.4f}` · Recall `{ov['recall']:.4f}` · F1 `{ov['f1']:.4f}` · FPR `{ov['fpr']:.4f}`",
        f"- **혼동 행렬:** TP={ov['tp']}, FP={ov['fp']}, TN={ov['tn']}, FN={ov['fn']}",
    ]
    if ov["exact_skill_accuracy"] is not None:
        lines.append(f"- **정확 스킬 일치율:** `{ov['exact_skill_accuracy']:.4f}`")

    lines.extend(
        [
            "",
            "## 스킬별 요약",
            "",
            "| 스킬 | TP | FP | TN | FN | Precision | Recall | F1 | 정탐률 | 오탐방어 | 경계정확도 |",
            "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|",
        ]
    )
    for skill in SKILLS:
        m = report["by_skill"][skill]
        pos = f"{m['positive_accuracy']:.2f}" if m["positive_accuracy"] is not None else "-"
        neg = f"{m['negative_accuracy']:.2f}" if m["negative_accuracy"] is not None else "-"
        bnd = f"{m['boundary_accuracy']:.2f}" if m["boundary_accuracy"] is not None else "-"
        lines.append(
            f"| `{skill}` | {m['tp']} | {m['fp']} | {m['tn']} | {m['fn']} | "
            f"{m['precision']:.4f} | {m['recall']:.4f} | {m['f1']:.4f} | {pos} | {neg} | {bnd} |"
        )

    lines.extend(
        [
            "",
            "## 유형별 요약",
            "",
            "| 유형 | 문항 | TP | FP | TN | FN | Accuracy |",
            "|---|---:|---:|---:|---:|---:|---:|",
        ]
    )
    for cat in CATEGORIES:
        m = report["by_category"][cat]
        lines.append(
            f"| `{cat}` | {m['total']} | {m['tp']} | {m['fp']} | {m['tn']} | {m['fn']} | {m['accuracy']:.4f} |"
        )

    if report["confusion_pairs"]:
        lines.extend(["", "## 주요 스킬 혼동 쌍", "", "| 기대 -> 예측 | 건수 |", "|---|---:|"])
        for pair, count in report["confusion_pairs"].items():
            lines.append(f"| `{pair}` | {count} |")

    if report["errors"]:
        lines.extend(
            [
                "",
                f"## 오분류 목록 ({len(report['errors'])}건)",
                "",
                "| ID | 대상 스킬 | 유형 | 판정 | 기대 | 예측 |",
                "|---|---|---|---|---|---|",
            ]
        )
        for err in report["errors"]:
            ident = err.get("eval_id") or err.get("case_id")
            exp_val = err["expected_skills"] if err["predicted_skills"] is not None else err["expected_trigger"]
            pred_val = err["predicted_skills"] if err["predicted_skills"] is not None else err["predicted_trigger"]
            lines.append(
                f"| `{ident}` | `{err['skill']}` | `{err['category']}` | {err['outcome']} | `{exp_val}` | `{pred_val}` |"
            )

    return "\n".join(lines) + "\n"


def _cmd_validate(args: argparse.Namespace) -> int:
    data, digest = load_dataset(args.dataset)
    result = validate_dataset(data, max_jaccard=args.max_jaccard)
    result["dataset_path"] = str(args.dataset)
    result["dataset_sha256"] = digest
    if args.json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        status = "PASS" if result["ok"] else "FAIL"
        print(f"[{status}] {result['total_cases']} cases | sha256={digest} | max_jaccard={result['max_observed_jaccard']}")
        for err in result["errors"]:
            print(f"  - {err}", file=sys.stderr)
    return 0 if result["ok"] else 1


def _cmd_export(args: argparse.Namespace) -> int:
    seed = None if args.no_shuffle else args.seed
    meta = export_blind(
        args.dataset,
        args.prompts,
        args.labels,
        seed=seed,
        include_target_skill=args.include_target_skill,
        fmt=args.format,
    )
    print(json.dumps(meta, ensure_ascii=False, indent=2))
    return 0


def _cmd_score(args: argparse.Namespace) -> int:
    report = score_predictions(
        args.labels,
        args.predictions,
        prompts_path=args.prompts,
        allow_partial=args.allow_partial,
    )
    if args.out_json:
        args.out_json.parent.mkdir(parents=True, exist_ok=True)
        args.out_json.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    md_text = format_score_markdown(report)
    if args.out_md:
        args.out_md.parent.mkdir(parents=True, exist_ok=True)
        args.out_md.write_text(md_text, encoding="utf-8")

    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
    else:
        print(md_text, end="")

    passed = True
    if args.min_f1 is not None and report["overall"]["f1"] < args.min_f1:
        passed = False
    if args.max_fp is not None and report["overall"]["fp"] > args.max_fp:
        passed = False
    return 0 if passed else 1


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)

    p_val = sub.add_parser("validate", help="Validate dataset schema, counts, and uniqueness")
    p_val.add_argument("--dataset", type=Path, default=DEFAULT_DATASET)
    p_val.add_argument("--max-jaccard", type=float, default=0.65)
    p_val.add_argument("--json", action="store_true")
    p_val.set_defaults(func=_cmd_validate)

    p_exp = sub.add_parser("export", help="Export blind prompts separated from ground-truth labels")
    p_exp.add_argument("--dataset", type=Path, default=DEFAULT_DATASET)
    p_exp.add_argument("--prompts", type=Path, required=True, help="Output path for blind prompts")
    p_exp.add_argument("--labels", type=Path, required=True, help="Output path for separated labels JSON")
    p_exp.add_argument("--seed", type=int, default=120, help="Deterministic shuffle seed (default: 120)")
    p_exp.add_argument("--no-shuffle", action="store_true", help="Disable deterministic shuffle")
    p_exp.add_argument(
        "--include-target-skill",
        action="store_true",
        help="Include target_skill in prompts for per-skill binary evaluation (labels still omitted)",
    )
    p_exp.add_argument("--format", choices=("jsonl", "json"), default="jsonl")
    p_exp.set_defaults(func=_cmd_export)

    p_score = sub.add_parser("score", help="Score a prediction file against separated labels")
    p_score.add_argument("--labels", type=Path, required=True, help="Separated labels JSON or master dataset")
    p_score.add_argument("--predictions", type=Path, required=True, help="Predictions JSON or JSONL file")
    p_score.add_argument("--prompts", type=Path, default=None, help="Optional prompts file for SHA-256 verification")
    p_score.add_argument("--allow-partial", action="store_true", help="Allow scoring a subset of cases")
    p_score.add_argument("--min-f1", type=float, default=None, help="Fail with exit 1 if overall F1 is lower")
    p_score.add_argument("--max-fp", type=int, default=None, help="Fail with exit 1 if overall FP exceeds limit")
    p_score.add_argument("--out-json", type=Path, default=None)
    p_score.add_argument("--out-md", type=Path, default=None)
    p_score.add_argument("--json", action="store_true")
    p_score.set_defaults(func=_cmd_score)

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        return args.func(args)
    except (ValueError, OSError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
