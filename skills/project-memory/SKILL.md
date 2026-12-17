---
name: project-memory
description: Use proactively when handing off active work to another session, when checkpointing progress before rate limits, for verifying workspace fingerprints on resume, or during session recovery (진행 중인 작업의 인계·체크포인트·복구·재개). Do NOT use for writing new specs or reviewing code.
---

# project-memory — 작업 인계와 안전 재개

진행 중인 개발·검증 작업의 결정, 파일 지문, 남은 시험, 소유권 번호를 기록해 다른 세션이나 모델이 손실 없이 이어받게 하는 독립 워커다.

## Input & Output Contract

- **Inputs:**
  - 현재 작업 트리(`HEAD`, `git status`), 진행 중 결정·열린 결함·남은 시험.
  - 기존 실행 장부 또는 이전 인계 문서.
- **Outputs:**
  - 단조 증가 인계 번호(`#N`)가 부여된 인계 문서(`handoff.md` 기반) 또는 재개 대조 리포트.
- **Output Format:**
  - `인계 메타/소유권 → 기준 커밋·파일 지문(수정/스테이징/미추적 포함) → 완료·보류·열린 결함 → 다음 1개 실행 명령`을 반환한다.

## Workflow

원 요청, 최신 정정, 제외 범위, 미결정 사항과 근거를 보존한다. 재개 시 변경된 요구에 연결된 작업과 시험만 다시 열고, 이전 가정을 사용자 결정으로 승격하지 않는다.

1. **기존 장부 확인**
   - 프로젝트에 기존 실행 장부나 현황판이 있으면 그 경로를 우선 확인한다.
   - 없으면 [인계 규칙](references/handoff-rules.md)에 따라 허용된 로컬 경로(`~/.my-dev-skills/handoffs/`)에 [인계 양식](assets/handoff.md)으로 작성한다.
2. **기준본 및 전체 지문 고정**
   - 작업 전환·주요 결정·중단 시 현재 소유자가 아래 세 가지를 기록한다.
   - 기준 커밋(`git rev-parse HEAD`)과 작업 트리 상태(`git status --short`).
   - 수정·스테이징·신규 미추적 파일의 상대 경로와 개별 SHA-256.
3. **소유권 이전 (인계 시)**
   - 기존 작성자의 작업 종료를 먼저 확인한다.
   - 새 담당자는 마지막 인계 번호와 파일 지문을 대조한 뒤 소유권을 넘겨받으며 번호를 `#N+1`로 올린다.
   - 이전 번호의 지연 결과는 자동 반영하지 않는다.
4. **비밀·개인정보 분리**
   - 저장소 공유 문서에는 상대 경로·결정·지문만 적는다.
   - 토큰·API 키·개인 설정·로컬 비밀 경로는 저장소 밖에 둔다.
5. **안전 재개 검증 (재개 시)**
   - 사용자 지시, 실제 파일 지문, 열린 변경(`git diff`, `git diff --staged`, 미추적 파일), 남은 시험을 재대조한다.
   - 자료가 달라졌으면 변경된 파일에 의존하는 시험·검토를 재실행한다.
   - 실행 장부가 존재하면 사람이 읽는 현황판은 장부 기준으로 갱신한다.
   - 사용량 한도로 멈출 때는 재개 위치를 보존하고 사용자 동의 없이 지정 모델을 바꾸지 않는다.

## Decision Matrix & Output Budget

| 상황 | 수행 작업 | 채팅 상한 | 산출물 배치 (When to Use) |
|---|---|---|---|
| Small (단일 체크포인트) | 지문 + 다음 1개 명령 갱신 | ≤ 15줄 | 장부 링크 + 변경된 3줄만 보고 |
| Medium (세션·모델 교체 인계) | 전체 `handoff.md` 작성·소유권 갱신 | ≤ 60줄 | 파일 저장 후 요약 표 + 재개 조건만 채팅 |
| Large (다단계 프로젝트 복구) | 지문 불일치 감사 + 재검증 계획 수립 | ≤ 100줄 | 불일치 파일 표 + 재실행 필요 시험 목록 |

- **Tradeoff:** 파일 전문이나 대화 로그를 인계 문서에 복사하면 재개 비용이 커지고, 스테이징·미추적 파일 해시를 빼면 조용한 드리프트가 발생한다.
- 핵심 결정과 정확한 지문만 남기고 불일치 경고는 생략하지 않는다.
- **감사 5항목 (Medium·Large):** 보고 말미에 수행자·모델 / 세션 수 / 범위·지문 / 실행 증거 / 미실행·한계를 표 또는 목록으로 남긴다(Small은 1줄 축약).

## Examples

### Good Example — 지문 스냅샷 수집 및 인계 요약

```bash
git rev-parse HEAD
git status --short
py -3 -X utf8 -B -c "import hashlib, pathlib; [print(p, hashlib.sha256(pathlib.Path(p).read_bytes()).hexdigest()[:12]) for p in ['README.md']]"
```

```markdown
### 인계 요약 (#3)
- **기준 커밋 / 상태:** `ca38cdc` · 수정 2건, 미추적 1건 (지문 일치 확인)
- **완료:** `tests/test_skills.py` 56/56 PASS (`exit 0`)
- **열린 항목 / 보류:** `plugin-eval` 재채점 대기 (Antigravity+Codex 사용)
- **다음 실행 명령:** `py -3 -X utf8 -B -m unittest discover -s tests`
- **저장 경로:** `~/.my-dev-skills/handoffs/my-dev-skills-r3.md`
```

```json
{"handoff_seq": 3, "head": "ca38cdc", "stale_files": [], "next_action": "run_plugin_eval"}
```

### Bad Example
- `git diff`만 보고 신규 미추적 파일이나 스테이징된 변경의 지문을 누락함.
- `.env` 내용이나 개인 API 토큰을 프로젝트 내 `HANDOFF.md`에 그대로 기록함.
- 이전 세션과 파일 해시가 달라졌는데도 기존 테스트 통과 기록을 그대로 믿고 다음 단계로 넘어감.

## Troubleshooting

- **재개 시 파일 SHA-256이 인계 기록과 불일치:** 외부 편집이나 미반영 변경이 발생한 상태다. `git diff`로 차이를 확인하고 영향받는 시험·검토를 재실행한다.
- **동시 인계로 소유권 번호가 충돌:** 단일 작성자 절차를 적용해 지연 결과를 보류하고 사용자 확인 후 단일 기준본으로 통합한다.
- **토큰·사용량 한도 임박:** 새 작업을 시작하지 말고 현재 지문·마지막 통과 명령·다음 1개 명령만 15줄 이내로 즉시 고정한다.

## Pre-Return Checklist

- [ ] `HEAD`, `git status`, 수정·스테이징·미추적 파일의 SHA-256을 모두 기록했는가?
- [ ] 이전 작성자 종료를 확인하고 인계 번호를 단조 증가(`#N+1`)했는가?
- [ ] 토큰·API 키·개인 설정이 저장소 공유 문서에 포함되지 않았는가?
- [ ] 재개 담당자가 바로 실행할 다음 1개 명령과 대조 조건을 적었는가?

## References & Related Skills

- 내부 참조: [인계 규칙](references/handoff-rules.md) · [인계 양식](assets/handoff.md)
- 관련 스킬 (Related Skills): 재개 후 구현·검증은 skills/build-verify, 회귀 비교는 skills/evolve-maintain, 모델 교체·전체 작업 재개 총괄은 skills/dev-council과 연계한다.
