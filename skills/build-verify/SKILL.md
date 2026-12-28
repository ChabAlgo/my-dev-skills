---
name: build-verify
description: Use proactively when implementing agreed requirements, when debugging code defects, for writing failing tests first, or during real-command build and test verification (합의된 요구 구현·결함 디버깅·실제 명령 검증). Do NOT use for requirement discovery or legacy impact analysis.
---

# build-verify — 시험 우선 구현과 실행 검증

## Input & Output Contract
확정 요구·검수 기준과 허용 범위에서 시험 또는 유지보수하기 좋은 구현을 만든다. 시험 설계만이면 입력·기대값까지, 구현은 변경 경로·명령·결과·한계를 보고한다.

## Workflow
동작 변경·결함·고위험·불확실한 작업은 [실행 절차](references/execution.md)를 먼저 읽는다. 동작 불변이 명백한 국소 변경은 대상과 결과를 직접 대조한다. 필수 시험은 유지한다. 기존 작업 보존, 동작 변경 전 실패 시험 또는 동등한 검증, 최종 수정 후 통합 재실행을 지킨다. 시험 설계만이면 아래 규칙을 적용하고 실행을 주장하지 않는다.

임계값은 직전·동일·직후 세 점을 설계하고 실행 범위라면 모두 시험한다. 표기만 고치는 경우는 구별 시험을 생략한다. 동작 변경 시 구별 입력을 먼저 고른다. 가능한 오답(복잡한 분기라면 두 종류)과 계약상 정답을 비교한다. 같으면 입력을 바꾸고, 차이를 드러내는 기대값을 회귀시험에 고정한다. 순서·원본 변경은 호출 후 상태도 확인한다.
- 시험 설계 시 계약의 각 분기를 바꾸거나 생략해 본다. 순서 뒤집기, 중복·재시도, 실패 뒤 재개처럼 결과가 갈리는 최소 사례를 고른다. 가능한 경우 한 입력으로 여러 오답을 가르되 독립 위험은 따로 시험한다.
- 구현 검수는 오답별 입력·정답·예상 오답·실행 결과를 기존 시험 기록에 남긴다. 저비용이면 격리 사본에서 대표 변형 1~2개를 실행한다. 정상안 오탐, 실행 오류, 미확인은 탐지로 세지 않는다. 시험 설계만 요청하면 예상값까지만 제시한다.
계약에 없는 형식을 임의로 지원하지 않는다. 수치 처리는 소수를 허용하면 입력 절삭과 결과 내림을 구별하고, 음수를 허용하면 음수 제외 오류도 잡는 예를 쓴다. 0·결측·빈 입력도 계약 범위에서 별도로 검증한다.

여러 모듈을 지나는 요청은 경계에서 잃을 수 있는 식별자·순서·저장 시점을 확인한다. 비동기 작업은 늦은 응답과 재시도를, 복구는 중단 전후 관측값과 중복 효과를 계약에 따라 비교한다.

## Decision Matrix & Output Budget
Small ≤ 15줄 · Medium ≤ 60줄 · Large ≤ 100줄. 다단계 모듈 구현은 [PLAN.md 양식](assets/plan-template.md)와 단계별 검증을 사용한다. 수행자·모델 / 세션 수 / 범위·지문 / 실행 증거 / 미실행·한계를 남긴다. Small은 한 줄로 줄인다.

## Examples
### Good Example
0.80 이상 통과라면 0.79 거부, 0.80과 0.81 통과를 기대한다.
### Bad Example
일반값만 확인하고 경계가 맞다고 선언한다.

## Troubleshooting
계약 충돌이나 필수 시험 미실행 시 완료를 보류한다. 같은 문제에서 수정이 3회 실패하면 중단하고 설계를 재검토한다.

## Pre-Return Checklist
누락·오탐·미검증과 금지 동작을 확인한다. 실행했다면 종료 코드와 실제 결과를 대조한다.

## References & Related Skills
[실행 절차](references/execution.md) · 요구 확인 skills/reverse-spec · 독립 검토 skills/independent-review
