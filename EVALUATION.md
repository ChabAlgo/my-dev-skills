# 평가 및 배포 무결성 검증 안내 (EVALUATION)

이 문서는 **My Dev Skills (v2.1.0)**의 두 가지 오프라인 검증 절차를 정의합니다.

1. **7개 스킬 트리거 평가 (`tools/trigger_eval.py`, `tools/trigger_cases.json`)**: 정탐·오탐·경계 105개 한국어 고유 문항을 라벨과 분리해 블라인드 내보내기하고, 모델/라우터 예측 파일을 채점합니다.
2. **배포 산출물 및 ZIP 패키지 무결성 검증 (`tools/delivery_check.py`)**: `git ls-files`와 디스크 실제 필수 파일을 비교하고, ZIP 패키지의 파일 누락·내용 해시 불일치·깨진 링크·금지 파일 혼입·경로 순회·`SHA256SUMS.txt`를 점검합니다.

> **범위 및 안전 원칙:** 모든 도구는 Python 3.11+ 표준 라이브러리만 사용하며 **로컬 오프라인 검증 전용**입니다. 원격 저장소 푸시, 태그 생성, GitHub Release 배포, 사용자 스킬 폴더(`~/.agents`, `~/.claude`, `~/.gemini`) 수정은 수행하지 않습니다.

---

## 1. 트리거 평가 데이터셋 (`tools/trigger_cases.json`)

### 구성 (7스킬 × 15문항 = 105개 고유 한국어 문항)

각 스킬마다 **정탐(`positive`) 5문항 + 오탐(`negative`) 5문항 + 경계(`boundary`) 5문항**으로 구성됩니다. 모든 문항은 기계적 템플릿이 아닌 실제 개발자 의도 기반의 한국어 고유 문장이며, `validate` 명령으로 중복·유사도(Jaccard < 0.65)·한글 포함 여부를 자동 검사합니다.

| 스킬 | 정탐 (`positive`) | 오탐 (`negative`) | 경계 (`boundary`) | 설계 핵심 기준 |
|---|---:|---:|---:|---|
| `dev-council` | 5 (T) | 5 (F) | 5 (2T / 3F) | 명시 호출 전용 준수: 정탐은 `/dev-council`·`$dev-council`·`My Dev Skills` 명시 호출 필수; 암묵 요청·개념 질의·`DEV-COUNCIL-WORKER` 재귀 차단·단순 파일 경로 언급은 오탐/경계 F |
| `reverse-spec` | 5 (T) | 5 (F) | 5 (2T / 3F) | 모호한 신규·변경 요구 인터뷰, 결정/가정 분리, `REQ-ID↔VER-ID` 초안; 단순 오타·이미 합의된 구현·완성 명세 읽기 전용 판정은 F |
| `build-verify` | 5 (T) | 5 (F) | 5 (2T / 3F) | 합의된 요구 TDD 구현, 원인 우선 디버깅, 실제 명령 실행 검증, 검토 지적 반영; 사전 요구 탐색·레거시 마이그레이션·읽기 전용 검토는 F |
| `evolve-maintain` | 5 (T) | 5 (F) | 5 (2T / 3F) | 기존 기능 진화, 호출자·직렬화 영향, DB/API 이식·멱등성·롤백, 전후 회귀 비교·ADR; 그린필드 기획·읽기 전용 검토·독립 신규 유틸 단일 버그는 F |
| `independent-review` | 5 (T) | 5 (F) | 5 (2T / 3F) | 파일 수정 없는 읽기 전용 diff/명세 감사, 심각도 5요소 표, `PASS`/`BLOCK`, `DEV-COUNCIL-WORKER` 단일 좌석 검토; 코드 수정·다중 세션 총괄은 F |
| `project-memory` | 5 (T) | 5 (F) | 5 (2T / 3F) | 세션 인계(`#N+1`), 한도 임박 체크포인트, `HEAD`·수정·스테이징·미추적 SHA-256 대조 복구; ADR 영구 기록·총괄 모델 교체·단순 문서 교정은 F |
| `self-improvement` | 5 (T) | 5 (F) | 5 (2T / 3F) | 반복 실패 패턴 추출, 격리 평가본 SHA-256 고정, 3회 통제 A/B 비교, 트리거 충돌 점검(비자동 수정); 승인된 스킬 파일 직접 편집·단발성 버그는 F |
| **합계** | **35** | **35** | **35** | **총 105문항 (기대 트리거 True 49 / False 56)** |

### 데이터셋 무결성 및 SHA-256 확인

평가 전후로 데이터셋이 오염되지 않았는지 `skills/self-improvement/references/eval-protocol.md` 규칙에 따라 SHA-256을 고정합니다.

```powershell
# Windows
py -3 -X utf8 -B tools/trigger_eval.py validate --json

# macOS / Linux
python3 -X utf8 -B tools/trigger_eval.py validate --json
```

---

## 2. 블라인드 라벨 분리 내보내기 및 예측 채점

### 2-1. 라벨 분리 내보내기 (`export`)

평가 대상 모델·라우터에는 **라벨·스킬명·유형·원본 ID가 제거된 프롬프트 파일만** 전달하고, 정답 라벨은 별도 경로에 격리합니다. 기본적으로 고정 시드(`--seed 120`)로 문항 순서를 셔플하고 불투명 ID(`EV-001`~`EV-105`)를 부여해 순서 및 ID 기반 라벨 누출을 차단합니다.

```powershell
# 다중 스킬 라우팅 평가용 (프롬프트에 eval_id, prompt만 포함)
py -3 -X utf8 -B tools/trigger_eval.py export `
  --prompts .\eval_out\prompts.jsonl `
  --labels .\eval_out\labels.json `
  --seed 120

# 스킬별 이진(Triggered True/False) 평가용 (target_skill만 추가, 라벨·유형 제외)
py -3 -X utf8 -B tools/trigger_eval.py export `
  --prompts .\eval_out\prompts_binary.json `
  --labels .\eval_out\labels_binary.json `
  --include-target-skill `
  --format json
```

### 2-2. 예측 파일 형식

채점기는 `.jsonl` 또는 `.json`(배열 또는 `{"predictions": [...]}`)을 지원하며 두 가지 모드를 판정합니다.

- **라우팅 모드(권장):** 각 문항에 `predicted_skill`(문자열 또는 `null`) 또는 `predicted_skills`(스킬명 배열)을 기록합니다.
  ```json
  {"eval_id": "EV-001", "predicted_skill": "reverse-spec"}
  {"eval_id": "EV-002", "predicted_skills": []}
  ```
- **이진 모드:** 각 문항에 `predicted_trigger` 또는 `triggered`(`true`/`false` 불리언)를 기록합니다.
  ```json
  {"eval_id": "EV-001", "predicted_trigger": true}
  ```

### 2-3. 예측 파일 채점 (`score`)

`--prompts`를 함께 전달하면 내보내기 시 기록된 `prompts_sha256`과 실제 프롬프트 파일 해시를 대조해 평가 입력 변조를 차단합니다.

```powershell
py -3 -X utf8 -B tools/trigger_eval.py score `
  --labels .\eval_out\labels.json `
  --predictions .\eval_out\predictions.jsonl `
  --prompts .\eval_out\prompts.jsonl `
  --min-f1 0.90 `
  --max-fp 3 `
  --out-json .\eval_out\score_report.json `
  --out-md .\eval_out\score_report.md
```

- **산출 지표:** 전체 및 스킬별 `TP/FP/TN/FN`, `Accuracy`, `Precision`, `Recall`, `F1`, `FPR`, 유형별(`positive`/`negative`/`boundary`) 정확도, 라우팅 정확 스킬 일치율(`exact_skill_accuracy`), 스킬 혼동 쌍(`expected -> predicted`), 오분류 상세 목록.
- **다회 실행 원칙:** 비결정성 모델 평가 시 동일 조건에서 최소 3회 실행해 평균과 분산을 비교하고, 1회만 실행했다면 `분산 미확인(n=1)`을 명시합니다.

---

## 3. `git ls-files` 비교 및 ZIP 패키지 누락 검증 (`tools/delivery_check.py`)

릴리스 전에 추적 누락 파일(예: `git add`를 빠뜨린 `skills/*/assets/*`, `skills/*/references/*`, `tests/test_skills.py`)이나 ZIP 아카이브 누락·오염을 차단합니다.

### 3-1. 디스크 필수 파일·링크·버전 점검 (`check-disk`)

`.git` 폴더가 없는 복사본에서도 동작합니다.

```powershell
py -3 -X utf8 -B tools/delivery_check.py check-disk --repo .
```

### 3-2. `git ls-files` vs 실제 필수 파일 비교 (`check-git`)

Git 저장소에서 `git ls-files -z` 출력과 디스크 실제 필수 파일(코어 루트 파일, 7개 스킬 `SKILL.md`·`references/`·`assets/`·`scripts/`, 마크다운 상대 링크 대상, `tests/test_*.py`, 존재하는 `tools/`·`EVALUATION.md`)을 대조합니다.

```powershell
py -3 -X utf8 -B tools/delivery_check.py check-git --repo . --json
```

검출 항목:
- `untracked_required`: 디스크에 존재하는 필수 파일이지만 `git ls-files`에서 누락된 항목 (`git archive` 패키징 시 누락 위험)
- `missing_on_disk`: 계약상 필수 파일이나 링크 대상이 디스크에 없는 항목
- `deleted_but_tracked`: `git ls-files`에 남아 있으나 디스크에서 삭제된 항목
- `forbidden_tracked`: `.env`, `preferences.json`, `providers.json`, `models-cache.json`, `__pycache__`, `*.pyc`, 레거시 `skills/*/resources/` 등 금지 파일 추적 여부

### 3-3. ZIP 패키지 누락·무결성 검증 (`check-zip`) 및 로컬 드라이런 (`pack-dry-run`)

```powershell
# 로컬 드라이런 ZIP 생성 + SHA256SUMS.txt 작성 + 즉시 검증 (실제 배포 아님)
py -3 -X utf8 -B tools/delivery_check.py pack-dry-run `
  --repo . `
  --out .\tmp_dist\my-dev-skills.zip `
  --sha256sums .\tmp_dist\SHA256SUMS.txt

# 기존 ZIP 파일을 저장소·체크섬 기준으로 감사
py -3 -X utf8 -B tools/delivery_check.py check-zip `
  --zip .\tmp_dist\my-dev-skills.zip `
  --repo . `
  --sha256sums .\tmp_dist\SHA256SUMS.txt `
  --json

# 통합 감사 (디스크 + Git(존재 시) + ZIP)
py -3 -X utf8 -B tools/delivery_check.py audit-all `
  --repo . `
  --zip .\tmp_dist\my-dev-skills.zip `
  --sha256sums .\tmp_dist\SHA256SUMS.txt
```

`check-zip` 검사 항목:
- 플랫 루트 및 단일 상위 래퍼 폴더(`my-dev-skills/` 등) 자동 인식
- 필수 파일 누락(`missing_required`) 및 스킬별 `references/`·`assets/` 비어 있음(`empty_resource_dirs`)
- 저장소 파일과의 SHA-256 내용 드리프트(`content_mismatches`)
- ZIP 내부 `README.md` 및 `skills/**/*.md`의 깨진 상대 링크·폴더 이탈(`broken_links`)
- `VERSION`·`README.md` 배지/태그·`CHANGELOG.md` 버전 불일치(`version_errors`)
- `.git/`, `__pycache__/`, `.env`, 로컬 설정 파일, 레거시 `resources/` 혼입(`forbidden_entries`)
- 경로 순회(`..`), 절대 경로, 드라이브 문자, 심볼릭 링크 엔트리(`unsafe_paths`), 중복 정규화 경로(`duplicate_entries`)
- `--sha256` 또는 `SHA256SUMS.txt` 해시 대조(`checksum_errors`)

---

## 4. 자동 테스트 및 종료 코드 규약

```powershell
# Windows 전체 단위 테스트 (기존 테스트 + tests/test_delivery.py)
py -3 -X utf8 -B -m unittest discover -s tests -v

# macOS / Linux
python3 -X utf8 -B -m unittest discover -s tests -v
```

| 종료 코드 | 의미 |
|---:|---|
| `0` | 검증·채점 기준 통과 |
| `1` | 기준 미달(`--min-f1`, `--max-fp`) 또는 필수 파일 누락·불일치·금지 항목 검출 |
| `2` | 입력 파일 형식 오류, SHA-256 변조 불일치, 비 Git 경로에서 `check-git` 호출 등 실행 오류 |

## 단일 스킬 후보 비교

`py -3 -X utf8 -B tools/triage_eval.py .`로 오판 재현용 32개 고정 사례를 실행한다. 마지막 인수에는 기존 소스 루트나 단독판 dev-council 폴더도 가능하다. 같은 사례를 세 번 실행해 일관성을 확인하되 표본 수는 32로 표시한다. 결과를 일반 정확도로 해석하지 않는다.

행동 비교는 스킬 미사용, v1.3.0, 후보, Superpowers, wshobson/agents의 버전과 주입 문서를 고정한다. 같은 프로젝트 사본, 모델과 추론 강도, 권한, 제한 시간으로 경계값 수정과 검토 전용 요청을 각각 새 세션에서 조건별 3회 이상 실행한다. 순서를 바꾸고 후보명을 가린 뒤 완료 요구, 금지 위반, 중대 결함을 먼저 채점한다. 실패와 중단도 분모에 넣는다. 품질 동등 조건에서만 질문 턴, 관측된 토큰, 호출 수와 실제 경과시간을 비교한다. 미관측은 0으로 환산하지 않는다.

표시 변경 완화 실험에서 API 설명·Python 반환값·치수·HTML 제목 4건은 의미 보존을 확인할 수 없어 strict 유지로 기준을 수정했다. 초기 28건 기준에서는 24건 일치하며 나머지 4건은 보수적 과잉 검토다. 신규 반례 4건을 포함한 정책 시험과 구분한다.

CSS는 다른 위험 신호가 없고 단일 padding 값이 1~99px 안에서 1~4px 변한 경우에만 완화한다. 0으로 바꾸거나 0에서 시작하면 기존 강도를 유지한다.
