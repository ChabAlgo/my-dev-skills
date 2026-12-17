---
name: build-verify
description: Use proactively when implementing agreed requirements, when debugging code defects, for writing failing tests first, or during real-command build and test verification (합의된 요구 구현·결함 디버깅·실제 명령 검증). Do NOT use for requirement discovery or legacy impact analysis.
---

# build-verify — 시험 우선 구현과 실행 검증

합의된 명세나 결함 리포트를 실패 시험 우선(TDD)과 원인 우선 디버깅으로 구현하고, 실제 명령 실행 결과로 검증해 보고하는 독립 워커다.

## Input & Output Contract

- **Inputs:**
  - 확정된 요구·검수 ID(`REQ-ID`/`VER-ID`) 또는 재현 가능한 결함 리포트.
  - 수정 대상 파일 범위와 기존 빌드·테스트 실행 환경.
- **Outputs:**
  - 최소 범위 코드 변경분과 신규·수정 자동 시험.
  - 변경 전후 실제 명령 실행 증거와 잔여 한계 보고서.
- **Output Format:**
  - 변경 파일 목록, 실패→통과 시험 기록(명령·종료 코드·통과 수).
  - 미실행·미검토 한계를 규모별 응답 예산에 맞춰 반환한다.

## Workflow

1. **기준선 고정**
   - 프로젝트 규칙과 현재 변경 내역을 확인하고 사용자가 원하는 결과·유지할 동작·제외 범위를 검수 ID별로 정리하고, 고정 입력, 기대값, 실행 환경을 확정한다.
   - 기존 미커밋 사용자 작업은 임의로 정리하거나 되돌리지 않는다.
2. **작업 계획 (다단계 구현 시)**
   - 변경 전체를 답변 하나에 보일 수 없는 다단계 작업만 [작업 계획 양식](assets/plan-template.md)을 작성한다.
   - 작업별 파일 책임, 입출력 인터페이스, 선행 순서, 완료 조건을 먼저 고정한다.
3. **실패 시험 우선 구현 (TDD)**
   - 동작 변경·결함 수정은 실패하는 시험을 먼저 작성·실행해 예상한 이유로 실패함을 확인한다.
   - 시험을 통과하는 최소 구현을 작성한 뒤 중복과 구조를 정리한다.
   - 장비·외부 연동으로 자동 시험이 불가하면 수동 재현 절차·사유·실제 관측값을 기록하고, 필수 시험 미실행 시 완료를 보류한다.
4. **원인 우선 디버깅 및 통합 검증**
   - [검증 체크리스트](references/verification-checklist.md)에 따라 통합본에서 빌드·시험 명령을 실행한다. 임계값은 직전·동일·직후 세 점을 모두 시험한다.
   - 실패하면 [디버깅 절차](references/debugging.md)로 근본 원인을 확인한 뒤 수정하고 같은 입력으로 재실행한다.
   - 같은 문제에서 수정이 3회 실패하면 중단하고 설계를 재검토한다.
   - 통과 주장은 최종 수정 이후 새로 실행한 명령의 종료 코드(`0`)와 전체 결과로만 한다.
5. **마무리 및 보고**
   - 변경 경로, 실행 증거, 남은 제약을 보고한다.
   - 별도 브랜치나 작업본을 썼다면 전체 시험 통과 후 병합·PR·보존 중 사용자 선택을 따른다.
   - 커밋·배포는 사용자 허용 범위에서만 수행하며, 미커밋 파일은 사용자 확인 없이 삭제하지 않는다.
   - 산업·보안 등 특수 분야는 skills/independent-review의 `domain-checks.md` 해당 절을 함께 점검한다.

## Decision Matrix & Output Budget

| 작업 규모 | 계획·검증 방식 | 채팅 상한 | 보고 구성 (When to Use) |
|---|---|---|---|
| Small (단일 결함·소수정) | 계획 생략, 실패→통과 시험 필수 | ≤ 15줄 | 원인·수정·시험 결과(종료코드)·미검토 한계 |
| Medium (단일 기능 구현) | 인라인 단계 + 체크리스트 검증 | ≤ 60줄 | 요약·변경 파일 표·명령별 종료코드·잔여 제약 |
| Large (다단계 모듈 구현) | `PLAN.md` 저장 + 단계별 통합 검증 | ≤ 100줄 | Executive Summary·검증 요약표·파일 링크 |

- **Tradeoff:** 작은 수정에 전체 시험 장부를 채우면 가독성이 떨어지고, 실행 없이 통과를 추정하면 거짓 완료가 발생한다.
- 통과 로그는 1줄(`명령 · 종료코드 0 · N/N 통과`)로 압축하되, 실패 시 핵심 traceback 5줄과 미검증 한계는 생략하지 않는다.
- **감사 5항목 (Medium·Large):** 보고 말미에 수행자·모델 / 세션 수 / 범위·지문 / 실행 증거 / 미실행·한계를 표 또는 목록으로 남긴다(Small은 1줄 축약).

## Examples

### Good Example — 결함 수정 검증 보고 (Small/Medium)

```bash
py -3 -X utf8 -B -m unittest tests/test_verdict.py
# 수정 전: FAIL (boundary 0.80 returned NG, expected OK) — exit 1
# 수정 후: Ran 8 tests in 0.02s — OK — exit 0
```

```diff
- return "OK" if score > threshold else "NG"
+ return "OK" if score >= threshold else "NG"
```

```markdown
- **원인:** `verdict.py:14`의 엄격 부등호(`>`)로 경계값 `score == threshold`가 `NG` 처리됨.
- **검증:** `unittest tests/test_verdict.py` 종료코드 `0` (8/8 통과, 수정 전 실패 확인 후 통과).
- **한계:** 단독 세션 구현·검증 완료(독립 검토 미수행; 필요 시 skills/independent-review 또는 skills/dev-council 요청).
```

### Bad Example
- 코드를 바꾼 뒤 시험을 다시 실행하지 않고 "로직상 통과할 것입니다"라고 완료 선언함.
- 원인 추적 없이 추측 수정 4회 이상을 반복함.
- 통과한 전체 테스트 로그 200줄을 채팅에 그대로 붙여 넣음.

## Troubleshooting

- **수정 전 상태에서 시험이 바로 통과함:** 결함을 재현하지 못한 테스트다. 입력 경계·호출 경로를 점검해 수정 전 실패를 먼저 확보한다.
- **동일 결함 수정 3회 연속 실패:** 증상 패치를 멈추고 인터페이스·상태 전이 가정 자체를 재검토해 사용자에게 대안을 보고한다.
- **테스트 러너 또는 외부 장비 미설치:** 실행 불가 사유와 환경 차단을 명시하고 완료를 보류(HOLD)하며, 가능한 단위 테스트와 수동 절차를 분리 보고한다.

## Pre-Return Checklist

- [ ] 원 요청과 최신 정정을 기준으로 각 필수 요구의 실제 결과를 대조했는가? 시험이 통과해도 다른 문제를 풀었거나 미확인 요구가 있으면 부분 완료로 남긴다.

- [ ] 동작 변경·결함 수정 전에 실패하는 시험을 실행해 예상 원인을 확인했는가?
- [ ] 최종 수정 이후 통합본에서 명령을 새로 실행해 종료 코드 `0`을 확인했는가?
- [ ] 기존 미커밋 사용자 작업을 훼손하지 않고 허용 범위 안에서만 변경했는가?
- [ ] 미실행 시험과 단독 세션 한계(독립 검토 필요 여부)를 명시했는가?

## References & Related Skills

- 내부 참조: [검증 체크리스트](references/verification-checklist.md) · [원인 우선 디버깅](references/debugging.md) · [작업 계획 양식](assets/plan-template.md)
- 관련 스킬 (Related Skills): 미합의 요구 구체화는 skills/reverse-spec, 기존 기능 회귀·이식은 skills/evolve-maintain, 읽기 전용 독립 검토는 skills/independent-review, 세션 인계는 skills/project-memory, 다중 모델 검토는 skills/dev-council을 활용한다.
