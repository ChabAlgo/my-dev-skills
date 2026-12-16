---
name: dev-council
description: >-
  Orchestrates a 3-stage software engineering lifecycle (1. Reverse-Prompt & Spec,
  2. Build & Verify, 3. Evolve, Port & Regression-Safe Maintenance) with selectable
  3-agent independent council feedback (hybrid external AI CLIs + internal subagent fallback).
  Use when designing a new project, implementing non-trivial features, or safely evolving/porting
  existing code where multi-agent cross-checking is desired. Do NOT use for simple Q&A or trivial
  one-line typo fixes.
---

# Dev Council (통합 3단계 + 선택형 3-에이전트 협의 오케스트레이터)

이 스킬은 **역프롬프트(명세) → 구현·검증 → 기능 추가·변경·이식(유지보수)** 전체 흐름을 조율하며, 중요한 결정마다 **사용자가 선택한 3개 에이전트의 독립 피드백**을 종합해 제시합니다.

> **재귀 위임 금지:** 환경 변수 `DEV_COUNCIL_WORKER=1`이 설정되어 있거나 프롬프트에 `WORKER-ONLY SESSION`이 명시된 경우, 이 스킬을 실행하지 않고 위임된 단일 검토/작업만 수행합니다.

## 진입 전 확인 (작업 크기별 강도 조절)
1. **단순 버그 수정 / 1~2줄 변경:** 전체 협의 생략 → 바로 수정 후 검증 명령 실행.
2. **신규 프로젝트 / 큰 기능:** 1단계(`reverse-spec`) → 2단계(`build-verify`) 순서로 진행.
3. **기존 기능 추가·수정·이식:** 3단계(`evolve-maintain`)를 중심으로 진행하되, 요구사항이 모호하면 1단계 역프롬프트를 짧게 선행.

## 3-에이전트 선택 & 실행 절차
1. 기본 프리셋은 `agents.config.json`의 `hybrid-trinity`이며, 사용자가 원하는 3개 에이전트(`--preset` 또는 `--agents a,b,c`)를 언제든 선택·교체할 수 있습니다. 프리셋 목록은 [에이전트 프리셋 안내](./references/presets.md)를 참고하세요.
2. 협의가 필요한 결정 시점에 검토 패킷(명세 초안, diff, 테스트 결과 등)을 임시 파일로 저장하고 [council.py](./scripts/council.py)를 실행합니다:
   ```bash
   python scripts/council.py run --stage <reverse-spec|build-verify|evolve-maintain> --packet <packet.md> [--preset hybrid-trinity | --agents a,b,c]
   ```
3. `manifest.json` 결과에서 `effective_mode`가 `subagent` 또는 `subagent_fallback`인 에이전트는, 생성된 `prompts/<agent_id>.md`를 **각각 독립된 새 서브에이전트**(서로의 결론 미공유)로 병렬 실행해 응답을 `responses/<agent_id>.md`에 기록합니다.
4. 3개 응답이 모두 모이면 [3-에이전트 협의 규약](./references/council-protocol.md)에 따라 **① 공통 합의(3/3) ② 이견 비교(사용자 선택) ③ 단독 리스크 경고(1/3 이상)**로 정리해 사용자에게 보고합니다.

## 연계 하위 스킬
- **1단계 (역프롬프트 & 명세):** `reverse-spec`
- **2단계 (구현 & 버그/누락 검증):** `build-verify`
- **3단계 (기능 추가·변경·이식 & 회귀 방지):** `evolve-maintain`
