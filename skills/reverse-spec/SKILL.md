---
name: reverse-spec
description: Use proactively when clarifying ambiguous requirements, when creating new feature specs, for drafting change proposals, or during pre-implementation discovery (신규·변경 요구사항 역프롬프트 인터뷰 및 명세 초안 작성). Do NOT use for simple typos, agreed implementations, or legacy impact analysis.
---

# reverse-spec — 요구사항 구체화 및 명세 작성

모호한 요구를 되돌리기 비싼 결정부터 인터뷰로 좁히고, 구현·검증 가능한 명세 초안(`SPEC.md` 또는 `CHANGE-NNN.md`)을 반환하는 독립 워커다.

## Input & Output Contract

- **Inputs:** 사용자 요청과 작업 제약(읽기 전용, 마감·환경), 대상 저장소의 기존 문서·진입점·테스트.
- **Outputs:** Small은 즉시 변경안·선택 기본값; Medium/Large는 핵심 질문 + 확정/가정 구분 명세 초안.
- **Output Format:** 질문별 선택지·장단점·추천안, 단일 정본 `요구-검수 추적표(REQ-ID ↔ VER-ID)`, `사용자 결정 / AI 가정 / 시제품 변경 / 미결정` 4대 구분.

## Workflow

1. **현행 근거 대조**
   - 먼저 누가 어떤 상황에서 무엇을 달성해야 하는지, 유지할 동작과 제외 범위를 파악한다. 사용자의 최신 정정과 명시적 제약을 우선한다. 질문 전에 프로젝트 규칙, 기존 명세·ADR, 실제 진입점과 허용된 기존 테스트 실행 결과를 먼저 확인한다.
   - 기존 정본 경로와 문서 체계가 있으면 그대로 재사용한다.
2. **작업 규모 판정**
   - [인터뷰 규칙](references/interview-rules.md)에 따라 Small / Medium / Large를 판별한다.
   - Small(단일 줄·오타·명확한 국소 수정): 되돌리기 어려운 결정이 없고 정보·권한이 충분하면 질문·템플릿·감사 요약 없이 즉시 처리하고 15줄 이내로 보고한다.
   - Medium / Large: 불확실하고 되돌리기 비싼 결정(데이터 스키마·계약·보안·판정 로직)부터 한 번에 최대 3개까지 질문한다(질문당 결정 1개, 중복 질문 금지).
   - **채팅 선게시 + 질문 창 병행:** 질문·선택지(한 줄 장단점·추천)를 **채팅에 먼저 쉬운 한글로 간결히 올린 뒤**, 질문 창에는 클릭용 짧은 라벨만 띄운다(추천안 첫 항목). 드래그 질문과 클릭 선택을 모두 지원하되 원시 JSON이나 장문으로 중복 출력하지 않는다. 도구 미지원 시 채팅만 사용한다. AI 임의 약어(`P1~P4`, `REQ-01` 등)는 쉬운 뜻 없이 단독 쓰지 않으며, '기타' 되묻기 시 확정 없이 설명 후 질문 창을 다시 띄운다.
   - 첫 인터뷰와 합의 전에는 프로젝트 파일을 만들거나 수정하지 않으며, 성급한 전체 추적표 대신 핵심 질문과 4대 구분에 집중한다.
3. **합의 후 명세 초안 작성**
   - 신규는 [시스템 명세 양식](assets/spec-template.md), 기존 기능 변경은 [변경 명세 양식](assets/change-template.md)을 따른다.
   - 문서 체계가 없을 때만 `docs/SPEC.md` 또는 `docs/CHANGES/`를 제안한다.
   - 읽기 전용 요청이면 디스크에 쓰지 않고 채팅에 압축 초안을 담는다.
4. **추적성 및 4대 구분 고정**
   - 각 `REQ-ID`를 담당 모듈, 입력, 기대 결과, 예외, 실행 명령, `VER-ID`와 연결한다. 한 요구에 여러 시험을 허용한다. 예시를 필수 조건으로 오인하지 말고, 사용자 관점의 성공 사례와 금지 사례를 짝지어 확인한다.
   - 사용자 결정·AI 가정·시제품에서 바뀐 판단·미결정 사항을 명시적으로 분리한다.
5. **확정 및 핸드오프**
   - 중요한 미결정 사항은 사용자 확인 후 확정한다.
   - 설계 전용 요청이면 제품 코드를 수정하지 않고 여기서 종료한다.

## Decision Matrix & Output Budget

| 작업 규모 | 질문·양식 적용 | 채팅 상한 | 산출물 배치 (When to Use) |
|---|---|---|---|
| Small (오타·단일 줄) | 질문·템플릿 생략 | ≤ 15줄 | 변경 diff·근거·선택한 기본값만 인라인 |
| Medium (단일 기능·변경) | 핵심 질문 1~3개 + 압축 표 | ≤ 60줄 | 합의 후 쓰기 허용 시 `CHANGE-NNN.md` 저장 후 링크 |
| Large (신규 시스템·다중 모듈) | 단계적 인터뷰 + 전체 명세 | ≤ 100줄 | 합의 후 쓰기 허용 시 `SPEC.md` 저장, 채팅에는 요약·핵심 결정·추적표만 |

- **Tradeoff:** 사소한 항목까지 물으면 진행이 지연되고, 고비용 결정을 임의 가정하면 재작업이 커진다.
- 저위험 기본값은 AI 가정으로 기록하고 진행하되, 되돌리기 비싼 결정과 미결정 사항은 생략하지 않는다.
- 흐름·계약·추적표에 같은 요구를 반복하지 않고 단일 정본 표로 통합한다. 해당 없는 섹션(예: CLI 전용의 UI 4상태)은 삭제하고 하단에 1줄로 생략 사유만 적는다.
- **감사 5항목 (Medium·Large):** 보고 말미에 수행자·모델 / 세션 수 / 범위·지문 / 실행 증거 / 미실행·한계를 표 또는 목록으로 남긴다(Small은 생략).

## Examples

### Good Example — 소형 오타 수정 (≤15줄)

```diff
- the line PLC will recieve the verdict over TCP.
+ the line PLC will receive the verdict over TCP.
```

- **근거:** 단순 철자 오타로 코드·테스트 영향 없음.
- **선택한 기본값:** `README.md:4` 1곳만 수정, 별도 명세 미생성.

### Good Example — 모호한 기능 인터뷰(합의 전, 파일 미생성) 및 합의 후 확정

```markdown
### 우선 확인 질문 (채팅 요약 · 질문 창에는 짧은 라벨만 표시)
1. **이미지 입력 방식** — A: 로컬 폴더 감시(운영 단순, 실시간 지연 있음) vs B: HTTP 업로드(확장 용이, 서버 추가 필요). **추천: A** (현행 CLI 구조와 일치).
*(호스트 질문 창 선택지: `로컬 폴더 감시 (Recommended)` / `HTTP 업로드`)*

### 결정·가정 구분
- **사용자 결정:** 기존 SQLite DB 재사용
- **AI 가정:** 실패 이미지는 `failed/` 하위 폴더로 격리 (추후 변경 가능)
- **미결정 사항:** 불량 임계값 소수점 반올림 규칙
```

합의 후 명세 확정 시에만 단일 정본 추적표와 저장 요약을 반환한다.

```json
{"artifact": "docs/SPEC.md", "req_count": 3, "open_questions": 0, "ready_for_build": true}
```

### Bad Example
- 단순 오타 1곳 수정에 3단계 인터뷰와 9섹션 `SPEC.md` 템플릿을 출력함.
- 선택지 장단점이나 추천 근거 없이 "어떻게 할까요?"만 나열함.
- 파일에 저장한 `SPEC.md` 전문(20KB)을 채팅에 그대로 복사함.

## Troubleshooting

- **기존 문서와 실제 코드가 불일치:** 추측으로 덮어쓰지 말고 양쪽 파일 경로와 차이를 기록한 뒤 정본을 사용자에게 확인한다.
- **요구 범위가 한 번에 다루기엔 과도함:** Phase 1(MVP)과 Phase 2(Non-Goals/후속)로 분리해 첫 구현 단위를 고정한다.
- **읽기 전용 환경에서 명세 작성 요청:** 파일을 쓰지 않고 단일 정본 추적표와 4대 구분만 60~100줄 예산 안에 반환한다.

## Pre-Return Checklist

- [ ] 질문 전 기존 문서·진입점·테스트를 먼저 대조하고 중복 질문을 피했는가?
- [ ] 되돌리기 비싼 결정부터 선택지·장단점·추천안으로 정리했는가?
- [ ] 사용자 결정·AI 가정·시제품 변경·미결정 사항을 명확히 구분했는가?
- [ ] 단일 정본 추적표(`REQ-ID ↔ VER-ID`)와 규모별 응답 예산을 지켰는가?

## References & Related Skills

- 내부 참조: [인터뷰 규칙](references/interview-rules.md) · [시스템 명세 양식](assets/spec-template.md) · [변경 명세 양식](assets/change-template.md)
- 관련 스킬 (Related Skills): 합의된 명세 구현은 skills/build-verify, 기존 기능 회귀·이식 분석은 skills/evolve-maintain, 명세 독립 검토는 skills/independent-review, 다중 모델 총괄은 skills/dev-council에 전달한다.
