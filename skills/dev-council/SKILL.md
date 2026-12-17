---
name: dev-council
description: Use when explicitly requested via dev-council or My Dev Skills for configuring multi-model setup, when coordinating multi-model delivery, during multi-model council reviews, or for switching council models (사용자가 dev-council 또는 My Dev Skills를 명시해 총괄·모델 설정·다중 모델 검토를 요청할 때만 호출). Do NOT trigger automatically for single-skill coding, standalone reviews, session handoffs, or concept questions.
---

# dev-council — 개발 총괄 및 다중 모델 검토

사용자가 명시적으로 호출한 작업의 모델 설정, 워커 단계 연결, 분산 구현, 독립 다중 검토와 인계를 관리한다.
하위 스크립트는 이 파일 기준 `scripts/` 절대 경로로 호출한다(Windows `py -3 -X utf8 -B`, 그 외 `python3 -X utf8 -B`).

> **재귀 위임 차단:** `DEV_COUNCIL_WORKER`·`JK_REVIEW_DELEGATED_BY` 환경 변수, 작업 지시의 `DEV-COUNCIL-WORKER`, 실행 폴더의 `.dev-council-worker` 감지 시 총괄을 중단하고 배정된 작업만 수행한다.

## Input & Output Contract

- **Inputs:** 사용자 요청, 작업 트리, 로컬 설정(`settings.py show`) 또는 T3 활성 공급자(`orchestrator_capabilities`).
- **Outputs:** 단계별 산출물(`SPEC.md`, 코드·시험, 검토 판정서, 인계 문서)과 최종 보고서.
- **Output Format:** 규모별 예산(Small ≤15줄 / Medium ≤60줄 / Large ≤100줄)과 [감사 푸터 양식](assets/audit-footer-template.md). 긴 산출물은 파일 저장 후 경로·핵심 표만 반환.

## Workflow

### 1. 최초 4단계 모델 설정
`settings.py show`로 설정을 확인한다. 저장값은 변경 요청 시에만 수정한다. 설정이 없으면 임의 추천 없이 4단계를 순서대로 묻는다. 사용자 결정 질문(초기 설정·범위 조정)은 선택지와 쉬운 한 줄 설명을 일반 채팅에 먼저 간결하게 올린 뒤 질문 창에는 짧은 선택 라벨만 띄운다(약어 단독·내용 중복 금지, 도구 미지원 시 채팅만 사용).
1. "단일 모델과 다중 모델 중 어느 방식으로 사용할까요?"만 묻고 답을 기다린다.
2. 메인을 지정하고 다중이면 서로 다른 기반 모델로 서브 1·2를 선택받는다(중복 시 재선택).
   - T3: `orchestrator_capabilities` 활성 목록 표시(`omittedModels`는 검색·직접 입력).
   - CLI: `settings.py catalog`의 설치 여부와 조회 시각 표시.
3. 모델별 지원 추론 강도를 확인한다(미확인 옵션 추정 금지; 미지원 시 기본값 한계 명시).
4. 검토 강도(`auto`/`light`/`standard`/`strict`), 병렬 여부, 저장·일회성을 확정한다. [설정 형식](references/presets.md) 참고.

### 2. 워커 라우팅 및 구현
- [의도 확인과 완료 기준](references/intent.md)을 적용해 필요한 워커만 로드한다: 명세 `skills/reverse-spec`, 구현·검증 `skills/build-verify`, 기존 변경·이식 `skills/evolve-maintain`, 독립 검토 `skills/independent-review`, 인계·재개 `skills/project-memory`, 반복 오류 평가 `skills/self-improvement`.
- 검토·설계 전용 요청에서는 제품 코드를 수정하지 않는다.
- 분산 구현은 메인이 공통 계약과 배타적 파일 범위를 먼저 고정하고 독립 작업만 별도 작업본에 병렬 배정한다(리뷰 CLI 구현 금지).

### 3. T3 Code 및 CLI 다중 세션 검토
- 검토 계획만 요청해도 허용된 기존 시험은 먼저 실행해 결과를 적고 지적별 심각도를 요구한다. 실행 금지 시 생략한다.
- **호스트 대조:** `inheritedProviderInstanceId`·`inheritedModel`이 지정 메인과 다르면 메인 인계를 우선한다. 명시 승인 시에만 현 호스트가 조율하며, 이때도 구현 메인은 지정 모델에 위임한다.
- **T3 절차:** [검토 실행 절차](references/council-protocol.md)에 따라 `t3-prepare` → `t3-record` → Strict 통과 시 `t3-recheck-prepare` → `t3-recheck-record`를 수행한다.
  - 호스트는 좌석에서 제외하고 메인부터 매번 새 `delegate_task`로 위임한다.
  - `interactionMode="default"`, 단일 Git은 `worktree`, 비 Git·멀티레포는 `shared` + 전후 스냅샷 비교.
  - 모델이 표시한 옵션만 전달한다(지원 시 `ultracode=false`·`fastMode=false`로 상속 차단). 폴링 없이 `next`를 기다린다.
  - 근거 등급은 `evidence="host-attested"`로 보고하며 제출 기록과 독립 관측 사실을 구분한다.
- **CLI 절차:** `council.py run`/`recheck` 종료 코드(`0` 통과, `1` 반려, `2` 오류, `3` 2차 대기)에 따라 처리한다.

## Decision Matrix & Output Budget

| 작업 규모 | 검토 강도 (`auto`) | 채팅 상한 | 필수 포함 항목 |
|---|---|---|---|
| Small (오타·단일 줄) | `light` 또는 미검토 한계 | ≤ 15줄 | 결과·실행 증거·미검토 한계 1줄 |
| Medium (단일 기능·결함) | `standard` (메인+서브 1) | ≤ 60줄 | 요약·핵심 표·5항목 감사 푸터 |
| Large (핵심 로직·보안·이식) | `strict` (3인 1차 + 2인 2차) | ≤ 100줄 | 요약·병합 지적표·5항목 감사 푸터 |

- **강도 결정:** 사용자 지정 강도가 위험 신호 기준보다 낮으면 사유를 알리고 올린다(명시적 `light`도 판정 변경·미시험 동작 변경이면 `strict`). 하향은 사용자만 정하며 명시적 3인 요청은 `strict`다.
- **Tradeoff:** 소형 수정에 3인 검토와 장문 절차를 붙이면 비용이 커지므로 위험 신호로 강도를 고른다. 필수 결함·데이터 손실 위험·미실행 한계는 생략하지 않는다.

## Examples

### Good Example — 준비·기록·5항목 감사 푸터

```bash
py -3 -X utf8 -B skills/dev-council/scripts/settings.py show
py -3 -X utf8 -B skills/dev-council/scripts/council.py t3-prepare --stage build-verify --packet review.txt --level strict
```

```json
{"host_thread_id":"HOST","child_thread_id":"CHILD","requested_model":"MODEL_ID","observed_model":null,"requested_options":{"reasoningEffort":"high"},"observed_options":null,"text":"근거\nNONCE: N\nSHA256: D\nVERDICT: PASS","isolation":"shared","status":"completed","git_before":"S","git_after":"S"}
```

```markdown
- 수행자·모델: 호스트(조율) / 좌석 0~2 독립 모델 | 세션 수: 1차 3 + 2차 2
- 범위·지문: HEAD `abc1234` · 검토본 SHA-256 `9f86...`
- 실행 증거: `unittest` 종료코드 0 (`evidence="host-attested"`) | 미실행·한계: 운영 부하 시험 미포함
```

### Bad Example
- 설정 부재 시 4단계 질문을 생략하고 임의 모델 3개를 자동 배정함.
- 호스트가 검토 좌석 0을 겸하거나 실패 좌석을 재실행해 PASS만 골라 기록함.
- 단순 오타 1곳 수정에 30줄 이상의 설정·검토 절차 설명을 덧붙임.

## Troubleshooting

- **T3 `worktree` 실패 (비 Git·멀티레포):** `isolation="shared"`로 전환하고 `git_before`·`git_after` 스냅샷 일치를 기록한다.
- **로컬 CLI 미설치·미지원:** 첫 검토 전 중단(종료 코드 2)한다. 설치 후 `council.py detect`로 확인하거나 T3 경로(`setup --catalog-mode t3`)를 사용한다.
- **토큰·사용량 한도 소진:** 임의 모델 대체를 금지하고 skills/project-memory로 지문과 재개 위치를 저장한 뒤 사용자 결정에 따라 교체한다.

## Pre-Return Checklist

- [ ] 호스트를 검토 좌석에서 제외하고 모든 좌석에 새 세션을 사용했는가?
- [ ] `evidence="host-attested"`와 CLI 실행 증거·미관측 필드를 정직하게 구분했는가?
- [ ] 규모별 응답 예산과 5항목 감사 푸터(소형은 1줄 축약)를 지켰는가?

## References & Related Skills

- 내부 참조: [검토 실행 절차](references/council-protocol.md) · [설정 형식](references/presets.md) · [감사 푸터 양식](assets/audit-footer-template.md)
- 연계 워커 (Related Skills): skills/reverse-spec · skills/build-verify · skills/evolve-maintain · skills/independent-review · skills/project-memory · skills/self-improvement
