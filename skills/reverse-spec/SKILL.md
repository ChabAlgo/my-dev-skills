---
name: reverse-spec
description: >-
  Stage 1 skill: Reverse-prompting and specification refinement. Interviews the user to uncover
  ambiguous requirements, Non-Goals, edge cases, and data/API contracts, runs a selectable 3-agent
  independent spec review, and writes or updates docs/SPEC.md or docs/CHANGES/NNN-*.md.
  Use before starting a new project, major feature, or whenever requirements feel incomplete.
---

# Stage 1: Reverse-Prompt & Spec (역프롬프트 & 명세 확정)

코드를 바로 작성하지 않고, **질문으로 요구사항의 빈틈을 먼저 메운 뒤** 되돌리기 비싼 결정만 명세로 고정합니다.

## 실행 절차

### 1. 현재 컨텍스트 스캔
- 기존 프로젝트라면 `AGENTS.md`, `docs/SPEC.md`, `docs/DECISIONS.md` 및 관련 소스 경로를 먼저 확인합니다.
- 이미 코드나 문서에 답이 있는 항목은 사용자에게 중복 질문하지 않습니다.

### 2. 역프롬프트 인터뷰 (핵심만 3~5문항)
모호하거나 되돌리기 비싼 결정만 추려 사용자에게 질문합니다:
- **목표 & Non-Goals:** 이번 단계에서 반드시 할 것과 **명시적으로 하지 않을 것**
- **예외 상황(Edge Cases):** 실패·빈 데이터·타임아웃·권한 오류 시 기대 동작
- **데이터 모델 & 입출력 계약:** 스키마, API 형식, 파일 포맷, 모듈 경계
- **실행 가능한 완료 기준:** 어떤 빌드·테스트 명령이 통과하면 완료로 볼 것인가

### 3. 명세 초안 작성 & 세부 수정
- **신규 프로젝트:** [spec-template.md](./resources/spec-template.md) 구조로 `docs/SPEC.md` 작성.
- **기존 프로젝트 변경/추가:** [change-template.md](./resources/change-template.md) 구조로 `docs/CHANGES/NNN-<slug>.md` 작성 (바뀌는 Delta만 기록).
- 사용자가 명세 수정을 요청하면 코드를 건드리기 전에 명세부터 즉시 갱신합니다.

### 4. 3-에이전트 독립 명세 검토 (선택 적용)
- 영향이 큰 설계라면 `dev-council`의 `council.py`를 `--stage reverse-spec`으로 실행해 3개 에이전트의 독립 피드백(누락된 예외, 계약 충돌, 더 나은 대안)을 수집합니다.
- **공통 합의 / 이견 / 단독 리스크**를 사용자에게 요약 보고하고 최종 확정(승인)을 받은 뒤 2단계(`build-verify`)로 넘깁니다.
