---
name: evolve-maintain
description: Use proactively when modifying existing features, when analyzing legacy impact, for migrating data schemas or APIs, or during before-and-after regression verification (기존 기능 추가·수정·이식의 영향 분석·호환성 보호·회귀 비교). Do NOT use for greenfield specs or read-only code reviews.
---

# evolve-maintain — 기존 기능 변경과 회귀 보호

기존 시스템의 기능 추가·수정·이식 시 영향 범위와 호환성을 먼저 분석하고, 변경 전후 기준선 회귀 비교로 안전하게 진화시키는 독립 워커다.

## Input & Output Contract

- **Inputs:**
  - 현행 저장소 코드, 버전, 미커밋 변경 상태.
  - 기존 데이터·스키마·API 소비자 목록과 변경·이식 목표.
- **Outputs:**
  - 영향 모듈·소비자 지도와 호환성·마이그레이션·복구 계획.
  - 변경 전후 회귀 대조표와 주요 결정 기록(ADR).
- **Output Format:**
  - `영향 범위 → 기준선 결과 → 호환성·복구 전략 → 전후 회귀 대조(새 실패/기존 실패/환경 차단/미실행)` 구조로 반환한다.

## Workflow

사용자가 바꾸려는 동작과 유지할 동작을 실제 사용 예로 구분한다. 기존 코드와 요청이 충돌하면 최신 명시적 요구를 기준으로 영향 범위를 확인한다. 인접한 문제는 무단으로 함께 수정하지 않는다.

1. **현행 상태 및 계약 대조**
   - 현행 버전, `git status`, 과거 버그, 공개 API·파일·DB 입출력 계약을 확인한다.
   - 기존 문서와 실제 동작이 다르면 양쪽 파일 경로와 근거를 그대로 기록한다.
2. **영향 범위 및 소비자 식별**
   - [회귀 기준](references/regression-guard.md)에 따라 직접 변경 모듈과 호출자를 식별한다.
   - 직렬화 소비자, 구버전 저장 데이터, CLI·설정 호환성까지 함께 점검한다.
3. **변경 전 기준선 확보**
   - 수정 전 데이터 사본과 고정 입력으로 기존 동작과 테스트 기준선을 기록한다.
   - 의도된 동작 변경에는 변경 근거와 새 기대값을 명시한다.
4. **호환성·마이그레이션·복구 검증**
   - 격리된 사본 환경에서 구버전 데이터 읽기, 마이그레이션 재시도(멱등성), 실패 후 롤백 복구를 확인한다.
   - 실제 구현·결함 수정 단계는 실패 시험 우선 원칙을 따른다.
5. **변경 전후 회귀 대조 및 기록**
   - 같은 입력으로 변경 전후 결과를 비교해 **새 실패 / 기존 실패 / 환경 차단 / 미실행**을 분리 보고한다.
   - 주요 구조·호환성 결정은 기존 기록 또는 [ADR 양식](assets/adr-template.md)에 남긴다.

## Decision Matrix & Output Budget

| 변경 성격 | 필수 호환성 확인 | 채팅 상한 | 산출물 배치 (When to Use) |
|---|---|---|---|
| Small (내부 국소 수정, 계약 유지) | 기존 관련 테스트 전후 비교 | ≤ 15줄 | 영향 없음 근거 + 전후 종료코드 요약 |
| Medium (옵션 추가·하위 호환 변경) | 구버전 입력 호환 + 소비자 점검 | ≤ 60줄 | 영향 표 + 전후 회귀 비교표 |
| Large (스키마·이식·Breaking 변경) | 격리 마이그레이션·재시도·롤백 + ADR | ≤ 100줄 | ADR/변경 문서는 파일 저장, 채팅에는 요약·위험표만 |

- **Tradeoff:** 호환성 계층을 과도하게 유지하면 복잡도가 늘고, 무검증 교체하면 기존 운영 데이터가 깨진다.
- 대안별 호환성·유지보수 비용을 표로 비교해 추천안을 제시하고, 데이터 손실 위험과 미실행 회귀는 생략하지 않는다.
- **감사 5항목 (Medium·Large):** 보고 말미에 수행자·모델 / 세션 수 / 범위·지문 / 실행 증거 / 미실행·한계를 표 또는 목록으로 남긴다(Small은 1줄 축약).

## Examples

### Good Example — 스키마 변경 영향 분석 및 전후 회귀 대조

```bash
git status --short
py -3 -X utf8 -B -m unittest discover -s tests
# 변경 전 기준선: 24/24 PASS (exit 0)
```

```markdown
### 영향 모듈 및 호환성
| 대상 | 영향 내용 | 호환성 전략 |
|---|---|---|
| `db/schema.py` | `lot_no` 컬럼 추가 | `ALTER TABLE` + 기본값 `NULL` (구버전 DB 읽기 유지) |
| `export/csv.py` | 조회 행 언패킹 | 컬럼명 기반 접근으로 전환해 순서 의존 제거 |

### 변경 전후 회귀 비교
| 구분 | 건수 | 근거 |
|---|---|---|
| 새 실패 | 0 | 신규 마이그레이션·재시도·롤백 시험 4/4 통과 (`exit 0`) |
| 기존 실패 | 0 | 기준선 24/24 유지 |
| 환경 차단 / 미실행 | 1 | 운영 PLC 실장비 연동 미실행 (수동 확인 필요) |
```

```json
{"breaking": false, "baseline_pass": 24, "after_pass": 28, "rollback_verified": true}
```

### Bad Example
- 변경 전 기준선 테스트나 구버전 데이터 사본 확인 없이 스키마를 바로 수정함.
- 기존 실패와 이번 변경으로 생긴 새 실패를 구분하지 않고 "일부 테스트 실패"로 뭉뚱그려 보고함.
- 마이그레이션 실패 후 롤백 경로를 검증하지 않고 완료 선언함.

## Troubleshooting

- **기존 문서와 실제 동작이 충돌:** 임의로 정본을 단정하지 말고 파일 위치·동작 증거를 함께 제시해 보호할 기준 동작을 확정한다.
- **마이그레이션이 중간 실패 후 재실행 시 깨짐:** 트랜잭션·멱등성 체크(`IF NOT EXISTS` 등)를 추가하고 부분 실패 복구 테스트를 먼저 통과시킨다.
- **회귀 테스트가 없는 레거시 모듈:** 변경 전에 핵심 입출력을 고정하는 특성화(Characterization) 테스트 1~3개를 추가해 기준선을 만든다.

## Pre-Return Checklist

- [ ] 변경 전 기준선 결과와 구버전 데이터·소비자 영향 범위를 먼저 확보했는가?
- [ ] 격리 환경에서 구버전 읽기·마이그레이션 재시도·실패 롤백을 확인했는가?
- [ ] 전후 비교에서 새 실패·기존 실패·환경 차단·미실행을 분리 보고했는가?
- [ ] 주요 구조·호환성 결정을 기존 기록 또는 ADR 양식에 남겼는가?

## References & Related Skills

- 내부 참조: [회귀 기준](references/regression-guard.md) · [ADR 양식](assets/adr-template.md)
- 관련 스킬 (Related Skills): 변경 범위 인터뷰는 skills/reverse-spec, 구현·디버깅은 skills/build-verify, 읽기 전용 검토는 skills/independent-review, 미완료 회귀 재개는 skills/project-memory, 다중 모델 Strict 검토는 skills/dev-council과 연계한다.
