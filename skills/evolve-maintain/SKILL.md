---
name: evolve-maintain
description: >-
  Stage 3 skill: Safe feature addition, modification, cross-project porting/migration, and
  regression-proof maintenance. Captures pre-change baselines, runs a selectable 3-agent
  impact & regression audit, updates ADRs (docs/DECISIONS.md) and Delta specs (docs/CHANGES/),
  and verifies zero regressions on existing functionality before committing. Use whenever
  extending, refactoring, or porting an existing codebase.
---

# Stage 3: Evolve, Port & Maintain (기능 추가 · 변경 · 이식 & 회귀 방지)

기존에 잘 동작하던 기능을 깨뜨리지 않으면서 **새 기능을 추가·수정하거나 다른 프로젝트/환경으로 이식**하는 유지보수 전용 절차입니다.

## 실행 절차

### 1. 변경 전 기준선(Baseline) 고정 — 가장 중요
코드를 한 줄도 수정하기 전에 다음을 먼저 기록합니다:
- 현재 `git status` / `git rev-parse --short HEAD` 확인 (작업 트리가 깨끗하지 않으면 먼저 정리/커밋)
- **기존 핵심 기능의 통과 증거** 확보 (기존 테스트·빌드 명령을 먼저 실행해 변경 전 PASS 상태 확인)

### 2. 영향도 분석 & Delta 변경 명세
- `docs/CHANGES/NNN-<slug>.md`에 **바뀌는 부분(Delta)**과 **절대 깨지면 안 되는 기존 기능 목록**을 적습니다.
- **이식(Porting / Migration) 작업인 경우** 추가로 확인합니다:
  - 경로/OS 차이(Windows ↔ Linux, 경로 구분자, 줄바꿈 CRLF/LF, 한글 인코딩)
  - 환경 의존성(MS Office COM vs LibreOffice, 로컬 파일 vs 클라우드 스토리지, Node/Python 버전)
  - 하위 호환성(기존 저장 데이터·설정 파일·기존 API 호출자가 그대로 동작하는지)

### 3. 3-에이전트 회귀·영향도 사전 협의
- 변경 명세와 영향 파일 목록을 패킷으로 묶어 `dev-council`의 `council.py`를 `--stage evolve-maintain`으로 실행합니다.
- [회귀 방지 가이드](./references/regression-guard.md)를 기준으로 3개 에이전트가 지적한 **기존 기능 파손 위험 및 대책**을 사용자에게 보고합니다.

### 4. 안전한 변경 적용 & 전후 비교 회귀 검증
- 2단계(`build-verify`) 방식으로 구현한 뒤, **1번에서 실행했던 기존 테스트 + 신규 기능 테스트**를 모두 다시 돌려 **변경 전 통과 항목이 단 하나도 깨지지 않았음**을 증명합니다.
- 기존 데이터/설정 포맷이 바뀌었다면 자동 마이그레이션 또는 호환 폴백을 테스트합니다.

### 5. 문서 동기화 & ADR · Git 커밋
- 되돌리기 비싼 결정이 바뀌었으면 [ADR 양식](./references/adr-template.md)으로 `docs/DECISIONS.md`에 기록합니다.
- `docs/SPEC.md`의 변경된 계약만 간결히 최신화하고, 변경 명세 상태를 `완료`로 바꾼 뒤 의미 있는 메시지로 Git 커밋합니다.
