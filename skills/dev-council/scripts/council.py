#!/usr/bin/env python3
"""Hybrid 3-Agent Council Runner (stdlib-only, cross-platform).

Supports:
  - Selecting any 3 agents from agents.config.json (via --preset or --agents)
  - Parallel independent execution of installed external AI CLIs (claude, codex, gemini, ...)
  - Automatic graceful fallback to independent role-based subagent briefs when a CLI is unavailable
  - Anti-recursion protection via DEV_COUNCIL_WORKER=1
  - SHA-256 snapshot integrity for the shared review packet
"""
from __future__ import annotations

import argparse
import concurrent.futures
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
from datetime import datetime
from pathlib import Path
from typing import Any

SCRIPT_DIR = Path(__file__).resolve().parent
SKILL_DIR = SCRIPT_DIR.parent
REPO_ROOT = SCRIPT_DIR.parents[2] if len(SCRIPT_DIR.parents) >= 3 else SKILL_DIR


def find_default_config() -> Path:
    candidates = [
        REPO_ROOT / "agents.config.json",
        SKILL_DIR / "agents.config.json",
        Path.cwd() / "agents.config.json",
    ]
    for c in candidates:
        if c.exists():
            return c
    return candidates[0]


DEFAULT_CONFIG = find_default_config()

STAGE_GUIDANCE = {
    "reverse-spec": (
        "목표: 1단계 [역프롬프트 & 명세 검토].\n"
        "이 명세/요구사항에서 모호한 점, 빠진 예외(Edge Case), Non-Goals 누락, "
        "되돌리기 비싼 데이터/API 계약 위험을 독립적으로 지적하고 사용자에게 꼭 물어봐야 할 질문 2~4개를 제시하라."
    ),
    "build-verify": (
        "목표: 2단계 [구현 & 버그/누락 검증].\n"
        "제시된 변경사항과 테스트 증거를 명세(SPEC/CHANGES)와 대조해 버그, 요구사항 누락, "
        "경계값 오류, 보안/시크릿 위험, 부족한 테스트 케이스를 독립적으로 판정(PASS / WARN / BLOCK)하라."
    ),
    "evolve-maintain": (
        "목표: 3단계 [기능 추가·변경·이식 & 회귀 방지].\n"
        "기존 기능 파손(회귀) 위험, 하위 호환성 깨짐, 타 환경 이식성 문제, "
        "ADR(결정 기록) 및 필수 회귀 테스트 항목을 독립적으로 검토하라."
    ),
}


def load_config(config_path: Path) -> dict[str, Any]:
    if not config_path.exists():
        raise FileNotFoundError(f"Config not found: {config_path}")
    return json.loads(config_path.read_text(encoding="utf-8"))


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def resolve_agents(
    cfg: dict[str, Any],
    preset_name: str | None,
    custom_agents: str | None,
) -> tuple[list[dict[str, Any]], bool]:
    presets = cfg.get("presets", {})
    all_agents = cfg.get("agents", {})
    allow_fallback = True

    if custom_agents:
        keys = [k.strip() for k in custom_agents.split(",") if k.strip()]
    else:
        pname = preset_name or cfg.get("default_preset", "hybrid-trinity")
        if pname not in presets:
            raise ValueError(f"Unknown preset '{pname}'. Available: {', '.join(presets.keys())}")
        preset = presets[pname]
        keys = list(preset["agents"])
        allow_fallback = bool(preset.get("allow_subagent_fallback", True))

    if len(keys) != 3:
        raise ValueError(f"Council requires exactly 3 agents, got {len(keys)}: {keys}")

    resolved: list[dict[str, Any]] = []
    for k in keys:
        if k not in all_agents:
            raise ValueError(f"Unknown agent '{k}'. Available: {', '.join(all_agents.keys())}")
        entry = dict(all_agents[k])
        entry["id"] = k
        if entry.get("mode") == "cli":
            binary = entry.get("binary", "")
            found = shutil.which(binary) if binary else None
            entry["binary_path"] = found
            if found:
                entry["effective_mode"] = "cli"
            elif allow_fallback:
                fb_id = entry.get("fallback_role")
                fb = dict(all_agents.get(fb_id, {})) if fb_id else {}
                entry["effective_mode"] = "subagent_fallback"
                entry["effective_label"] = fb.get("label", entry["label"])
                entry["effective_focus"] = fb.get("focus", entry.get("focus", ""))
            else:
                entry["effective_mode"] = "unavailable"
        else:
            entry["effective_mode"] = "subagent"
        resolved.append(entry)

    return resolved, allow_fallback


def build_independent_prompt(
    agent: dict[str, Any],
    stage: str,
    packet_text: str,
    packet_hash: str,
) -> str:
    stage_desc = STAGE_GUIDANCE.get(stage, STAGE_GUIDANCE["reverse-spec"])
    focus = agent.get("effective_focus") or agent.get("focus", "")
    return (
        "[WORKER-ONLY SESSION — DO NOT TRIGGER DEV-COUNCIL OR DELEGATE FURTHER]\n"
        f"당신은 3-에이전트 협의회의 독립 검토자입니다.\n"
        f"- 담당 역할: {agent.get('role', agent['id'])}\n"
        f"- 중점 관점: {focus}\n"
        f"- 검토본 SHA-256: {packet_hash}\n\n"
        f"{stage_desc}\n\n"
        "반드시 아래 Markdown 형식으로 간결하고 근거 있게 답변하라:\n"
        "### 판정\n- `PASS` | `WARN` | `BLOCK` 중 하나와 한 줄 요약\n\n"
        "### 핵심 의견 (최대 4개)\n- ...\n\n"
        "### 누락 · 버그 · 회귀 리스크\n- (없으면 '특이 리스크 없음')\n\n"
        "### 사용자 확인 질문 또는 대안 제안\n- ...\n\n"
        "--- 검토 대상 패킷 시작 ---\n"
        f"{packet_text}\n"
        "--- 검토 대상 패킷 끝 ---\n"
    )


def run_cli_agent(
    agent: dict[str, Any],
    prompt: str,
    anti_recursion_env: str,
    timeout_sec: int,
) -> dict[str, Any]:
    cmd_template = agent.get("command") or []
    cmd = [prompt if part == "{prompt}" else part for part in cmd_template]
    env = dict(os.environ)
    env[anti_recursion_env] = "1"
    try:
        proc = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            env=env,
            timeout=timeout_sec,
        )
        return {
            "agent_id": agent["id"],
            "label": agent["label"],
            "mode": "cli",
            "status": "completed" if proc.returncode == 0 else "error",
            "returncode": proc.returncode,
            "output": (proc.stdout or "").strip(),
            "stderr": (proc.stderr or "").strip(),
        }
    except Exception as exc:
        return {
            "agent_id": agent["id"],
            "label": agent["label"],
            "mode": "cli",
            "status": "error",
            "returncode": -1,
            "output": "",
            "stderr": str(exc),
        }


def cmd_detect(cfg: dict[str, Any]) -> int:
    print("=== Installed AI CLI Detection ===")
    for aid, info in cfg.get("agents", {}).items():
        if info.get("mode") == "cli":
            b = info.get("binary", "")
            path = shutil.which(b)
            status = f"FOUND ({path})" if path else "NOT FOUND (will fallback to subagent in hybrid mode)"
            print(f"  - {aid:20s} [{b:8s}] : {status}")
    return 0


def cmd_list_presets(cfg: dict[str, Any]) -> int:
    print("=== Available 3-Agent Council Presets ===")
    for pname, pinfo in cfg.get("presets", {}).items():
        mark = " (default)" if pname == cfg.get("default_preset") else ""
        print(f"  * {pname}{mark}")
        print(f"    - {pinfo.get('description', '')}")
        print(f"    - Agents: {', '.join(pinfo.get('agents', []))}")
    print("\n=== Individual Selectable Agents (--agents a,b,c) ===")
    for aid, info in cfg.get("agents", {}).items():
        print(f"  - {aid:22s} ({info.get('mode')}) : {info.get('label')}")
    return 0


def cmd_prepare_or_run(
    cfg: dict[str, Any],
    stage: str,
    packet_path: Path,
    preset: str | None,
    custom_agents: str | None,
    out_dir: Path,
    execute_cli: bool,
    timeout_sec: int,
) -> int:
    anti_env = cfg.get("anti_recursion_env", "DEV_COUNCIL_WORKER")
    if os.environ.get(anti_env) == "1":
        print(f"[BLOCKED] {anti_env}=1 detected. Recursive council invocation is disabled.", file=sys.stderr)
        return 2

    if not packet_path.exists():
        print(f"[ERROR] Packet file not found: {packet_path}", file=sys.stderr)
        return 1

    raw_bytes = packet_path.read_bytes()
    packet_hash = sha256_bytes(raw_bytes)
    packet_text = raw_bytes.decode("utf-8", errors="replace")

    agents, _ = resolve_agents(cfg, preset, custom_agents)

    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    run_dir = out_dir / f"{stamp}_{stage}"
    prompts_dir = run_dir / "prompts"
    responses_dir = run_dir / "responses"
    prompts_dir.mkdir(parents=True, exist_ok=True)
    responses_dir.mkdir(parents=True, exist_ok=True)

    (run_dir / "packet.sha256").write_text(f"{packet_hash}  {packet_path.name}\n", encoding="utf-8")

    manifest: dict[str, Any] = {
        "stage": stage,
        "packet": str(packet_path.resolve()),
        "sha256": packet_hash,
        "run_dir": str(run_dir.resolve()),
        "agents": [],
    }

    cli_jobs: list[tuple[dict[str, Any], str]] = []
    for ag in agents:
        prompt = build_independent_prompt(ag, stage, packet_text, packet_hash)
        pfile = prompts_dir / f"{ag['id']}.md"
        pfile.write_text(prompt, encoding="utf-8")
        entry = {
            "id": ag["id"],
            "label": ag.get("effective_label", ag["label"]),
            "requested_mode": ag["mode"],
            "effective_mode": ag["effective_mode"],
            "prompt_file": str(pfile),
            "response_file": str(responses_dir / f"{ag['id']}.md"),
            "status": "pending_subagent" if ag["effective_mode"] != "cli" else "ready_cli",
        }
        manifest["agents"].append(entry)
        if execute_cli and ag["effective_mode"] == "cli":
            cli_jobs.append((ag, prompt))

    if execute_cli and cli_jobs:
        with concurrent.futures.ThreadPoolExecutor(max_workers=len(cli_jobs)) as pool:
            futs = {
                pool.submit(run_cli_agent, ag, pr, anti_env, timeout_sec): ag
                for ag, pr in cli_jobs
            }
            for fut in concurrent.futures.as_completed(futs):
                res = fut.result()
                rpath = responses_dir / f"{res['agent_id']}.md"
                body = res["output"] if res["status"] == "completed" else f"[CLI ERROR rc={res['returncode']}]\n{res['stderr']}"
                rpath.write_text(body, encoding="utf-8")
                for m_ag in manifest["agents"]:
                    if m_ag["id"] == res["agent_id"]:
                        m_ag["status"] = res["status"]

    (run_dir / "manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )

    # Create synthesis report template
    lines = [
        f"# 3-에이전트 협의 보고서 ({stage})",
        f"- **검토본 SHA-256:** `{packet_hash}`",
        f"- **실행 폴더:** `{run_dir}`",
        "",
        "## 참여 에이전트 3인",
    ]
    for m_ag in manifest["agents"]:
        lines.append(f"- **{m_ag['label']}** (`{m_ag['id']}`) — 방식: `{m_ag['effective_mode']}`, 상태: `{m_ag['status']}`")
    lines.extend(
        [
            "",
            "## 1. 공통 합의 (3/3 일치)",
            "- (총괄 에이전트가 3개 응답을 읽고 공통 합의 사항 정리)",
            "",
            "## 2. 이견 발생 (사용자 선택 필요)",
            "| 항목 | 찬성/제안 A | 반대/제안 B | 트레이드오프 |",
            "| :--- | :--- | :--- | :--- |",
            "| ... | ... | ... | ... |",
            "",
            "## 3. 단독 경고 (버그 · 누락 · 회귀 리스크)",
            "- (1명이라도 지적한 리스크를 누락 없이 기록)",
            "",
            "## 4. 사용자 최종 결정",
            "- [ ] 승인 및 다음 단계 진행",
        ]
    )
    (run_dir / "council_report.md").write_text("\n".join(lines) + "\n", encoding="utf-8")

    print(json.dumps(manifest, ensure_ascii=False, indent=2))
    return 0


def cmd_self_test(cfg: dict[str, Any]) -> int:
    with tempfile.TemporaryDirectory() as td:
        td_path = Path(td)
        pkt = td_path / "sample_spec.md"
        pkt.write_text("# Sample Spec\n- Goal: Verify 3-agent council preparation.\n", encoding="utf-8")

        # 1. Verify hybrid preset resolves 3 agents
        agents, _ = resolve_agents(cfg, "hybrid-trinity", None)
        assert len(agents) == 3

        # 2. Verify subagent preset prepares 3 independent prompts + SHA-256 + report
        rc = cmd_prepare_or_run(
            cfg=cfg,
            stage="reverse-spec",
            packet_path=pkt,
            preset="subagent-roles",
            custom_agents=None,
            out_dir=td_path / "runs",
            execute_cli=False,
            timeout_sec=30,
        )
        assert rc == 0
        run_dirs = list((td_path / "runs").iterdir())
        assert len(run_dirs) == 1
        rdir = run_dirs[0]
        assert (rdir / "packet.sha256").exists()
        assert (rdir / "manifest.json").exists()
        assert (rdir / "council_report.md").exists()
        assert len(list((rdir / "prompts").glob("*.md"))) == 3

        # 3. Verify anti-recursion guard
        os.environ[cfg.get("anti_recursion_env", "DEV_COUNCIL_WORKER")] = "1"
        try:
            rc_blocked = cmd_prepare_or_run(
                cfg=cfg,
                stage="build-verify",
                packet_path=pkt,
                preset="subagent-roles",
                custom_agents=None,
                out_dir=td_path / "runs",
                execute_cli=False,
                timeout_sec=30,
            )
            assert rc_blocked == 2
        finally:
            os.environ.pop(cfg.get("anti_recursion_env", "DEV_COUNCIL_WORKER"), None)

    print("[OK] council.py self-test passed (preset resolution, 3 prompts, SHA-256, anti-recursion).")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="Hybrid 3-Agent Council Runner")
    parser.add_argument("--config", type=Path, default=DEFAULT_CONFIG, help="Path to agents.config.json")
    sub = parser.add_subparsers(dest="cmd", required=True)

    sub.add_parser("detect", help="Detect installed external AI CLIs")
    sub.add_parser("list-presets", help="List available 3-agent presets and individual agents")
    sub.add_parser("self-test", help="Run built-in self-test without calling external APIs")

    for name in ("prepare", "run"):
        p = sub.add_parser(name, help=f"{name.title()} a 3-agent independent council session")
        p.add_argument("--stage", required=True, choices=["reverse-spec", "build-verify", "evolve-maintain"])
        p.add_argument("--packet", required=True, type=Path, help="Markdown/text file containing the spec or diff packet")
        p.add_argument("--preset", default=None, help="Preset name from agents.config.json")
        p.add_argument("--agents", default=None, help="Comma-separated 3 agent IDs (overrides --preset)")
        p.add_argument("--out", type=Path, default=Path(".council_runs"), help="Output directory for run artifacts")
        p.add_argument("--timeout", type=int, default=180, help="Per-CLI timeout in seconds")

    args = parser.parse_args()
    cfg = load_config(args.config)

    if args.cmd == "detect":
        return cmd_detect(cfg)
    if args.cmd == "list-presets":
        return cmd_list_presets(cfg)
    if args.cmd == "self-test":
        return cmd_self_test(cfg)
    if args.cmd in ("prepare", "run"):
        return cmd_prepare_or_run(
            cfg=cfg,
            stage=args.stage,
            packet_path=args.packet,
            preset=args.preset,
            custom_agents=args.agents,
            out_dir=args.out,
            execute_cli=(args.cmd == "run"),
            timeout_sec=args.timeout,
        )
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
