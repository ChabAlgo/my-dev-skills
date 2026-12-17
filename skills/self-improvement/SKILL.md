---
name: self-improvement
description: Use proactively when analyzing recurring failures, when comparing baseline vs candidate skill or prompt changes, for running controlled A/B evaluations, or during trigger-overlap audits (반복 오류 분석 및 스킬·절차 개선안 통제 비교 평가). Do NOT use for ordinary feature implementation or one-off bug fixes.
---

# self-improvement — 반복 오류 분석과 통제 개선 평가

반복되는 실패·재작업 원인을 추출하고, 격리된 평가 데이터에서 기존본(Baseline)과 개선 후보(Candidate)를 통제 비교해 적용 가치를 검증하는 독립 워커다.

> **비자동 수정 원칙:** 분석·평가 도중 활성 스킬 파일과 검수 기준을 자동으로 수정하지 않는다. 실제 반영은 별도의 승인된 변경 작업과 독립 검토를 거쳐 진행한다.

## Input & Output Contract

- **Inputs:**
  - 반복 실패·재작업 기록, 기존 버전(Baseline), 제안 개선 후보(Candidate).
  - 격리 평가 시나리오와 고정 기대값.
- **Outputs:**
  - 원인·재현 분석, 격리 평가본 SHA-256 지문, 기준본 vs 후보 통제 비교표.
  - 트리거 겹침 점검 결과와 적용 권고/보류 판정.
- **Output Format:**
  - [비교 기록 양식](assets/comparison.md)과 [평가 프로토콜](references/eval-protocol.md)에 따라 지표별 비교표·부작용·복구 버전을 반환한다.

## Workflow

필수 요구 누락, 금지 범위 침범, 중대 결함이 있으면 비용 절감으로 상쇄하지 않는다. 같은 과제·모델·강도에서 추가 질문 수, 호출 수, 실제 토큰과 경과 시간을 각각 비교한다. 관측하지 못한 값은 미상으로 남긴다.

1. **실패 패턴 추출 및 범위 분리**
   - 실패·재작업 기록에서 증상, 재현 입력, 근본 원인, 영향 범위를 식별한다.
   - 프로젝트 전용 동작은 프로젝트 회귀 사례로 남기고, 공통 개선 후보에서 사내 데이터·비밀·개인 경로를 제거한다.
2. **격리 평가본 고정**
   - [평가 프로토콜](references/eval-protocol.md)에 따라 평가 입력과 기대값을 별도 사본 폴더에 격리하고 SHA-256 지문을 기록한다.
   - [비교 기록 양식](assets/comparison.md)에 기존 버전, 제안 변경, 성공 조건, 중단 조건을 먼저 적는다.
3. **동일 조건 다회 비교 실행**
   - 기존본에서 실패하거나 품질이 낮았던 시나리오를 먼저 고정한다.
   - 같은 환경·모델·추론 강도에서 기존본과 후보를 각각 **3회 이상** 실행한 통과율·품질·회귀·재시도·시간을 비교한다(1회 실행 시 `분산 미확인(n=1)` 명시).
   - 직접 측정할 수 없는 값(예: 미관측 토큰)은 추정하지 않고 `미확인`으로 둔다.
4. **트리거 충돌 점검**
   - 신규·수정 스킬의 `description`과 호출 조건이 기존 스킬과 겹쳐 오탐(FP)이나 경합을 일으키지 않는지 대조한다.
5. **보류 게이트 및 권고 보고**
   - 평가 자료가 변경되었거나 필수 시험이 누락되면 비교를 보류한다.
   - 재현 결과, 부작용, 되돌릴 기준 버전과 함께 적용 권고/보류를 보고한다.

## Decision Matrix & Output Budget

| 평가 규모 | 실행 기준 | 채팅 상한 | 산출물 배치 (When to Use) |
|---|---|---|---|
| Small (단일 규칙·문구 개선) | 실패 시나리오 1~2개 × 3회 비교 | ≤ 15줄 | 전후 통과율·부작용 여부·권고 판정 |
| Medium (단일 스킬 구조 개편) | 정적 검사 + 시나리오 3~6개 비교 | ≤ 60줄 | 비교표 + 트리거 충돌 점검 + 결과 파일 링크 |
| Large (번들 전체 아키텍처 평가) | 다중 벤치마크 + 블라인드 채점 | ≤ 100줄 | 요약 비교표·회귀 여부·상세 JSON/MD 경로 링크 |

- **Tradeoff:** 1회 실행 결과만으로 성급히 채택하면 비결정성 노이즈에 속고, 기준 없이 무한 튜닝하면 평가 시나리오에 과적합된다.
- 고정 격리 평가본과 중단 조건을 먼저 잠그고, 미측정·단회 실행 한계는 생략하지 않는다.
- **감사 5항목 (Medium·Large):** 보고 말미에 수행자·모델 / 세션 수 / 범위·지문 / 실행 증거 / 미실행·한계를 표 또는 목록으로 남긴다(Small은 1줄 축약).

## Examples

### Good Example — 격리 평가 지문 고정 및 통제 비교표

```bash
py -3 -X utf8 -B -c "import hashlib, pathlib; print(hashlib.sha256(pathlib.Path('evals/cases.json').read_bytes()).hexdigest())"
```

```markdown
### 통제 비교 요약 (Baseline `v1.1.0` vs Candidate `v1.2.0`)
- **격리 평가본:** `workspace/evals/cases.json` (`sha256:8c4e...`, 변경 없음)
- **조건:** 동일 모델·강도, 시나리오 6건 × 3회 실행(총 18회)

| 지표 | 기존 (`v1.1.0`) | 후보 (`v1.2.0`) | 근거 |
|---|---|---|---|
| 단언 통과율 | 73.5% (25/34) | 100.0% (34/34) | `grading.json` |
| 블라인드 평균 (10점) | 8.00 | 9.05 | `codex_blind.json` |
| 트리거 오탐 | 2건 | 0건 | 7개 스킬 설명 대조 |
| 관측 토큰 | 미확인 | 미확인 | 하네스 미노출 |

- **판정:** 적용 권고 (복구 태그: `v1.1.0`, 적용 전 skills/independent-review 검토 필요)
```

```json
{"baseline": "v1.1.0", "candidate": "v1.2.0", "runs_per_case": 3, "dataset_changed": false, "recommendation": "adopt_after_review"}
```

### Bad Example
- 평가 중에 후보에 유리하도록 채점 기준이나 평가 입력을 수정함.
- 1회 실행 결과만 보고 분산 한계를 숨긴 채 "항상 100% 개선됨"이라고 보고함.
- 승인 없이 활성 `SKILL.md`를 바로 덮어씀.

## Troubleshooting

- **평가 도중 평가 데이터 해시가 변경됨:** 비교 결과를 무효화하고 보류한다. 원본 격리 사본을 복원한 뒤 처음부터 재실행한다.
- **기존본과 후보의 통과율 차이가 1회 실행 오차 범위 내:** 실행 횟수를 3~5회로 늘려 분산을 확인하거나, 개선 효과가 미미하면 채택을 보류한다.
- **신규 설명이 기존 스킬 트리거와 겹침:** `Do NOT use when ...` 제외 조건을 양쪽 스킬에 명시하고 경계 프롬프트로 재검증한다.

## Pre-Return Checklist

- [ ] 격리 평가본의 SHA-256이 비교 전후로 변하지 않았음을 확인했는가?
- [ ] 동일 조건에서 3회 이상 비교했거나, 1회 실행 시 `분산 미확인(n=1)`을 명시했는가?
- [ ] 수정된 스킬 설명이 기존 스킬 트리거와 겹치지 않는지 대조했는가?
- [ ] 분석·평가 도중 활성 스킬과 검수 기준을 자동 수정하지 않았는가?

## References & Related Skills

- 내부 참조: [평가 프로토콜](references/eval-protocol.md) · [비교 기록 양식](assets/comparison.md)
- 관련 스킬 (Related Skills): 승인된 개선안의 실제 반영·시험은 skills/build-verify, 반영 전 읽기 전용 검토는 skills/independent-review, 다중 모델 검증은 skills/dev-council과 연계한다.
