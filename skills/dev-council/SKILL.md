---
name: dev-council
description: Use when the user explicitly invokes dev-council or My Dev Skills. Do NOT trigger automatically. 명시 호출 시 질문·조사·기획·개발·수정·검토·인계·배포를 총괄한다.
---

# dev-council — 개발 총괄 및 다중 모델 검토

하위 스크립트는 이 파일 기준 `scripts/` 절대 경로로 호출한다(Windows `py -3 -X utf8 -B`, 그 외 `python3 -X utf8 -B`).

> **재귀 위임 차단:** `DEV_COUNCIL_WORKER`·`JK_REVIEW_DELEGATED_BY` 환경 변수, 작업 지시의 `DEV-COUNCIL-WORKER`, 실행 폴더의 `.dev-council-worker` 감지 시 총괄을 중단하고 배정된 작업만 수행한다.

## Input & Output Contract

- **Inputs:** 사용자 요청, 작업 트리, 로컬 설정(`settings.py show`) 또는 T3 활성 공급자(`orchestrator_capabilities`).
- **Outputs:** 요청한 결과부터 답한다. [작업별 완료 기준](references/workflow.md)에 맞는 산출물만 만든다.
- **Output Format:** 규모별 예산(Small ≤15줄 / Medium ≤60줄 / Large ≤100줄)과 [감사 푸터 양식](assets/audit-footer-template.md). 긴 산출물은 파일 저장 후 경로·핵심 표만 반환.

## Workflow

인용·언급만이면 실행하지 않는다. 최신 제한을 지키고 허용된 작업만 나눈다.

### 1. 최초 4단계 모델 설정
위험을 먼저 판단한다. 단순 설명에는 설정과 검토를 생략한다. 설정 조회·위임 시 `settings.py show`를 확인하고 변경 요청 시에만 저장한다. 설정이 필요하고 저장값이 없을 때만 [첫 설정 네 단계](references/first-run.md)를 순서대로 진행한다. 결정 질문은 쉬운 설명을 채팅에 먼저 쓰고 질문 창에는 짧은 선택지만 표시한다. 도구가 없으면 채팅만 쓴다.

### 2. 워커 라우팅 및 구현
- 단순 설명·명확한 가역적 한 줄 수정은 추가 자료 없이 요청 범위와 결과만 확인한다. 그 외에는 [상황별 실행](references/workflow.md)에서 현재 단계만 고른다. 구현·검수에는 [완료 기준](references/intent.md)을 적용한다. 일반판은 형제 SKILL.md, 단독판은 아래 guide.md를 사용한다.
- 브레인스토밍·심층 인터뷰·중요한 설계 불확실성은 reverse-spec의 설계 탐색과 해당 분야 자료만 먼저 읽는다. 검토·설계만이면 코드를 수정하지 않는다.
- 결론과 검증부터 쓴다. 확정 조건을 재질문하지 않는다. 인터뷰는 미정 위험을 먼저 점검하고 충돌이 없을 때만 추천 사례와 실패 시 대가를 보여 주고 답이 필요한 결정만 보통 0~1개 묻는다. 같은 사실을 표와 본문에 반복하지 않는다. 위험·미검증은 남긴다.
- 모듈마다 새 에이전트를 호출하지 않는다. 독립 검토 좌석은 합치지 않는다. 같은 단계의 허용된 독립 조회는 한 번에 읽는다. 이미 아는 경로는 목록 탐색을 생략한다.
- 시험 설계만이면 build-verify 본문·계약·관련 호출부를 묶어 읽고 구별 입력과 기대값을 제시한다. 구현·수정·실제 검증은 실행 절차와 기존 시험까지 필수다. 오답별 근거나 필수 자료 누락은 미완료다. 검토 강도는 유지한다.
- 분산 구현은 메인이 공통 계약과 배타적 파일 범위를 먼저 고정하고 독립 작업만 별도 작업본에 병렬 배정한다(리뷰 CLI 구현 금지).

요구가 충돌하면 모든 추천 규칙보다 이 절차가 우선한다. 충돌하는 결정과 그에 의존하는 선택은 추천·구현을 보류한다. 양립 불가 사례와 선택별 손실을 밝히고 어느 조건을 우선할지 묻는다. 질문 금지 시 미결로 남긴다. 충돌이 해소되면 해당 선택부터 재개한다.

### 3. 호스트 및 CLI 검토

최초 실행에 고유 `--request-id`를 쓰고 호스트 위임 직전 좌석별 `claim` 성공을 확인한다. [중복 발송 방지](references/council-protocol.md#중복-발송-방지)를 따른다.
- 검토 계획만 요청해도 허용된 기존 시험은 먼저 실행해 결과를 적고 지적별 심각도를 요구한다. 실행 금지 시 생략한다.
- **호스트 대조:** `inheritedProviderInstanceId`·`inheritedModel`이 지정 메인과 다르면 메인 인계를 우선한다. 명시 승인 시에만 현 호스트가 조율하며, 이때도 구현 메인은 지정 모델에 위임한다.
- **Orca 조율 세션:** [Orca 절차](references/orca.md)로 설정·검토한다.
- **T3 절차:** [검토 실행 절차](references/council-protocol.md)에 따라 `t3-prepare` → `t3-record` → Strict 통과 시 `t3-recheck-prepare` → `t3-recheck-record`를 수행한다.
  - 호스트를 제외하고 매번 새 `delegate_task`를 사용한다. 격리·옵션·기록 규칙은 위 절차에서 확인한다.
- **CLI 절차:** `council.py run`/`recheck` 종료 코드(`0` 통과, `1` 반려, `2` 오류, `3` 2차 대기)에 따라 처리한다.

### 4. 완료 판단
1. 요구별 기대 결과와 금지 조건을 실행 기록에 대조한다.
2. 재개 시 후보와 증거가 유효한지 확인한다.
3. 다음 상태를 구분한다.

| 신호 | 처리 |
|---|---|
| 작업표 작성 완료 | 검토 자료 확인 |
| 시험 통과 | 사용자 시나리오 대조 |
| 검증 미상 | 부족한 근거 명시 |
| 검토 반려 | 원인과 재현 절차 기록 |

## Decision Matrix & Output Budget

| 작업 규모 | 검토 강도 (`auto`) | 채팅 상한 | 필수 포함 항목 |
|---|---|---|---|
| Small (오타·단일 줄) | `light` 또는 미검토 한계 | ≤ 15줄 | 결과·실행 증거·미검토 한계 1줄 |
| Medium (단일 기능·결함) | `standard` (메인+서브 1) | ≤ 60줄 | 요약·핵심 표·5항목 감사 푸터 |
| Large (핵심 로직·보안·이식) | `strict` (3인 1차 + 2인 2차) | ≤ 100줄 | 요약·병합 지적표·5항목 감사 푸터 |

- **강도 결정:** 사용자 지정 강도가 위험 신호 기준보다 낮으면 사유를 알리고 올린다(명시적 `light`도 판정 변경·미시험 동작 변경이면 `strict`). 하향은 사용자만 정하며 명시적 3인 요청은 `strict`다.
- **Tradeoff:** 소형 수정에 3인 검토와 장문 절차를 붙이면 비용이 커지므로 위험 신호로 강도를 고른다. 필수 결함·데이터 손실 위험·미실행 한계는 생략하지 않는다.

## Examples

### Good Example
수행자·모델 / 세션 수 / 범위·지문 / 실행 증거 / 미실행·한계를 남긴다. 설정이 비면 첫 설정 네 단계를 지킨다. T3는 `evidence="host-attested"`로 기록한다. [명령 예시](references/commands.md)

### Bad Example
호스트가 검토를 겸하거나 실패 좌석을 반복해 통과 결과만 제출한다.

## Troubleshooting

- **T3 `worktree` 실패 (비 Git·멀티레포):** `isolation="shared"`로 전환하고 `git_before`·`git_after` 스냅샷 일치를 기록한다.
- **로컬 CLI 미설치·미지원:** 첫 검토 전 중단(종료 코드 2)한다. 설치 후 `council.py detect`로 확인하거나 T3 경로(`setup --catalog-mode t3`)를 사용한다.
- **토큰·사용량 한도 소진:** 임의 모델 대체를 금지하고 인계 모듈로 지문과 재개 위치를 저장한 뒤 사용자 결정에 따라 교체한다.

## Pre-Return Checklist

- [ ] 호스트를 검토 좌석에서 제외하고 모든 좌석에 새 세션을 사용했는가?
- [ ] `evidence="host-attested"`와 CLI 실행 증거·미관측 필드를 정직하게 구분했는가?
- [ ] 규모별 응답 예산과 5항목 감사 푸터(소형은 1줄 축약)를 지켰는가?

## References & Related Skills

- 내부 참조: [검토 실행 절차](references/council-protocol.md)
- 연계 워커 (Related Skills): skills/reverse-spec · skills/build-verify · skills/evolve-maintain · skills/independent-review · skills/project-memory · skills/self-improvement
