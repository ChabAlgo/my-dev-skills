---
name: build-verify
description: >-
  Stage 2 skill: Incremental implementation and multi-layer verification. Implements approved
  specs in small vertical slices, runs real build/test/runtime commands to catch bugs and
  omissions, and triggers a selectable 3-agent independent review before marking work complete.
  Use when implementing an approved SPEC or CHANGE document and verifying quality.
---

# Stage 2: Build & Verify (구현 & 버그·누락 다중 검증)

확정된 명세(`docs/SPEC.md` 또는 `docs/CHANGES/NNN-*.md`)를 **작은 동작 단위로 나누어 구현**하고, 말로 된 확인 대신 **실행 증거 + 3-에이전트 독립 검증**으로 버그와 누락을 걸러냅니다.

## 실행 절차

### 1. 작은 수직 단위로 구현
- `AGENTS.md`의 모듈 경계(SoC)와 금지 규칙을 준수합니다.
- 한 번에 거대하게 바꾸지 않고, 끝까지 동작하는 작은 단위로 구현하며 변경 중 명세와 어긋나는 발견이 생기면 먼저 명세에 반영합니다.

### 2. 실행 가능한 자체 검증 (생략 금지)
구현 직후 [검증 체크리스트](./references/verification-checklist.md)를 기준으로 실제 명령을 실행해 증거를 확보합니다:
- **정적/빌드 검사:** 컴파일, 타입 체크, 번들 빌드 통과
- **기능·경계값 테스트:** 정상 입력(Happy Path) + 빈 값·오류 입력·예외 경로 실제 실행
- **라이브 기동/UI 검증:** 서버나 UI가 있다면 실제 실행해 HTTP 200·콘솔 에러 0건·핵심 조작 흐름 확인

### 3. 3-에이전트 독립 버그·누락 리뷰
- `git diff` 요약 + 요구사항 체크리스트 + 실제 실행 로그를 하나의 검토 패킷으로 묶어 `dev-council`의 `council.py`를 `--stage build-verify`로 실행합니다.
- 3개 에이전트 중 어느 한 곳이라도 **`BLOCK`(재현 가능한 버그, 요구사항 누락, 시크릿 노출, 미검증)**을 지적하면 수정 후 테스트를 재실행합니다.
- `WARN`이나 에이전트 간 이견이 있으면 사용자에게 표로 제시해 반영 여부를 확정받습니다.

### 4. 완료 보고 & Git 체크포인트
- 수정 파일 목록, 실제 실행한 테스트 명령과 결과, 3-에이전트 판정 요약(반영/보류 사유 포함)을 정리하고, 허용된 범위에서 단위 Git 커밋을 남깁니다.
