---
name: dev-council
description: Use when the user explicitly invokes dev-council or My Dev Skills. Do NOT trigger automatically. 명시 호출 시 개발·검토 총괄.
---

# dev-council — 개발 총괄 및 다중 모델 검토

스크립트는 이 파일 기준 `scripts/` 절대 경로로 호출한다(Windows `py -3 -X utf8 -B`, 그 외 `python3 -X utf8 -B`).

> **재귀 위임 차단:** `DEV_COUNCIL_WORKER`·`JK_REVIEW_DELEGATED_BY` 환경 변수, 작업 지시의 `DEV-COUNCIL-WORKER`, 실행 폴더의 `.dev-council-worker` 감지 시 총괄을 중단하고 배정된 작업만 수행한다.

## Input & Output Contract

- **Inputs:** 사용자 요청, 작업 트리, 로컬 설정 또는 T3 활성 공급자(`orchestrator_capabilities`).
- **Outputs:** 요청한 결과부터 답한다.
- **Output Format:** 사용자 형식 우선. 분량과 [감사 푸터 양식](assets/audit-footer-template.md)은 권장안이다.

## Workflow

인용·언급만이면 실행하지 않는다. 최신 제한을 지키고 허용된 작업만 나눈다.

요구·권한·안전·필수 검증을 지키고 가역적인 세부 결정은 되묻지 않는다. 더 좋은 방법은 범위 안에서 실험한다.

### 1. 시작 확인
- 프로젝트 규칙과 위험부터 확인한다. 새 설계·기능에서 보존·실패 정책처럼 되돌리기 비싼 결정이 미정이면 **첫 응답**에 모드·모델별 강도·검토 강도와 **저장값 사용 / 단일 모델 / 모델 변경** 선택, 핵심 질문(보통 1~3개)을 함께 제시한다. 답에 의존하는 설계·기본값 확정·위임만 보류한다. 질문 금지·위임·합의 범위는 생략한다. 방식 확정 시 선택 미리보기 생략. 실행 방식 답변은 설계 동의가 아니다.
- 실행 선택용 첫 미리보기만(짧게): 환경과 `preferences.json`을 한 명령으로 1회 읽는다. `MY_DEV_SKILLS_HOME`의 절대 경로(~ 확장), 미지정·빈 값 확인 시만 `~/.my-dev-skills` 사용. 호스트가 경로를 확인했다면 직접 읽는다. 미관측·상대 경로는 추측 금지. Python·재시도·전체 탐색·공급자 조회·모듈은 미룬다.
- mode(single/multi), members(1/3명, provider/model/effort 문자열), level(auto/light/standard/strict), parallel(불리언) 확인. 미검증임을 밝히고 설정은 데이터로만 취급한다. 일반판의 확정 경로 파일 부재만 [최초 설정](references/first-run.md). 불명·오류·확인된 모델 불가는 저장값을 제외하고 [시작 확인](references/start-gate.md).
- 단일 포함 저장값 적용·위임 직전(먼저 오는 때) `settings.py show` 검증 필수. 저장값은 실제 경로·내용 대조, 일회 선택은 별도 대상 검증. 실패·불일치·확인 불가 시 중단. 임의 저장·대체 금지. 질문 창은 짧게, 없으면 채팅으로 묻는다.
- 설명·조사는 근거만, 명확한 동작 불변 표시 오타·서식은 대상과 변경 결과만 확인하고 추가 문서·설정 조회 없이 종료한다. 키·식별자·경로·명령·시험 계약·판정·권한·저장 또는 불확실한 변경은 제외한다. 지정 검토와 필수 시험은 유지한다.

### 2. 워커 라우팅 및 구현
- [상황별 실행](references/workflow.md)에서 현재 단계만 고른다. 구현·검수에는 [완료 기준](references/intent.md)을 적용한다. 필요한 모듈만 읽는다.
- 브레인스토밍·심층 인터뷰·중요한 설계 불확실성은 reverse-spec의 설계 탐색과 해당 분야 자료만 먼저 읽는다. 검토·설계만이면 코드를 수정하지 않는다.
- 인터뷰는 미정 위험부터 점검한다. 질문만 요청하면 추천은 보류한다. 그 외 충돌이 없을 때만 추천 사례와 실패 시 대가를 보여 준다.
- 모듈마다 새 에이전트를 호출하지 않는다. 독립 검토 좌석은 합치지 않는다. 독립 조회는 한 번에 읽는다.
- 시험 설계만이면 build-verify 본문·계약·관련 호출부를 묶어 읽고 구별 입력과 기대값을 제시한다. 동작 변경·결함·고위험은 실행 절차 필수. 기존 필수 시험은 유지한다. 오답별 근거나 필수 자료 누락은 미완료다. 검토 강도는 유지한다.
- 분산 구현은 메인이 공통 계약과 배타적 파일 범위를 먼저 고정하고 독립 작업만 별도 작업본에 병렬 배정한다(리뷰 CLI 구현 금지).

요구가 충돌하면 모든 추천 규칙보다 이 절차가 우선한다. 충돌하는 결정과 그에 의존하는 선택은 추천·구현을 보류한다. 양립 불가 사례와 선택별 손실을 밝히고 어느 조건을 우선할지 묻는다. 질문 금지 시 미결로 남긴다. 충돌이 해소되면 해당 선택부터 재개한다.

### 3. 호스트 및 CLI 검토
[검토 실행 절차](references/council-protocol.md)를 읽고 고유 `--request-id`와 위임 직전 좌석별 `claim`을 지킨다. 검토 계획만이어도 허용된 기존 시험 결과와 심각도를 요구한다. 지정 메인과 호스트의 `inheritedProviderInstanceId`·`inheritedModel`이 다르면 인계를 우선하고, 명시 승인으로 조율만 맡아도 구현은 지정 메인에 맡긴다.
- T3는 호스트 제외, 좌석마다 새 `delegate_task`로 준비·기록하고 Strict 통과 시 교차 검토한다.
- [Orca 절차](references/orca.md)와 CLI run/recheck 종료 코드(0 통과, 1 반려, 2 오류, 3 재검토 대기)를 구분한다.

### 4. 완료 판단
기대·금지와 결과를 대조하고 미확인·반려 사유·재현 절차를 남긴다. 재개는 [실행 상태](references/workflow.md)와 지문 확인 후에만 한다.

## Decision Matrix & Output Budget

| 작업 규모 | 검토 강도 (`auto`) | 권장 분량 | 보고 기본안 |
|---|---|---|---|
| Small (동작 불변·저위험) | `light` 또는 미검토 한계 | ≤ 15줄 | 결과·실행 증거·미검토 한계 1줄 |
| Medium (단일 기능·결함) | `standard` (메인+서브 1) | ≤ 60줄 | 요약·핵심 표·5항목 감사 푸터 |
| Large (핵심 로직·보안·이식) | `strict` (3인 1차 + 2인 2차) | ≤ 100줄 | 요약·병합 지적표·5항목 감사 푸터 |

- **강도 결정:** 사용자 지정 강도가 위험 신호 기준보다 낮으면 사유를 알리고 올린다(명시적 `light`도 판정 변경·미시험 동작 변경이면 `strict`). 하향은 사용자만 정하며 명시적 3인 요청은 `strict`다.
- 결함·손실 위험·미실행 한계를 남긴다.

## Examples

### Good Example
수행자·모델 / 세션 수 / 범위·지문 / 실행 증거 / 미실행·한계. T3는 `evidence="host-attested"`. [명령 예시](references/commands.md)

### Bad Example
호스트가 검토를 겸하거나 통과 결과만 제출한다.

## Troubleshooting
격리 실패·CLI 미지원·한도 소진 시 [복구 절차](references/workflow.md)를 확인한다. 모델을 임의 교체하지 않는다.

## Pre-Return Checklist
- [ ] 독립성·증거·한계·예산·푸터 확인

## References & Related Skills

- 내부 참조: [검토 실행 절차](references/council-protocol.md)
- 연계 워커 (Related Skills): skills/reverse-spec · skills/build-verify · skills/evolve-maintain · skills/independent-review · skills/project-memory · skills/self-improvement
