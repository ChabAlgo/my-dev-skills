# 변경 이력

## v1.2.1

- `dev-council`에서 `disable-model-invocation: true`를 제거해 Antigravity(T3 Code 포함)·Claude Code·Codex 3개 앱 모두에서 스킬 목록에 정상 노출되도록 수정했습니다(명시 호출 제한은 `description` 규칙으로 유지).
- `reverse-spec`(역프롬프트 인터뷰)과 `dev-council`(초기 설정·주요 의사결정)에 **채팅 선게시 + 대화형 질문 창 병행** 규칙을 추가했습니다. 채팅에는 드래그해 사이드 채팅으로 묻기 좋은 간결한 요약(선택지·한 줄 장단점·추천)을 먼저 올리고, 질문 창에는 클릭용 짧은 라벨만 표시해 중복을 피하며 질문 도구가 없는 환경에서는 채팅만으로 진행합니다.
- `dev-council`의 `description` 트리거에서 하위 워커(`project-memory`, `independent-review`)와 겹치는 문구를 정리하고 `reverse-spec`의 `Good Example`을 합의 전 파일 미생성·질문 창 규칙에 맞게 정합화했습니다(`plugin-eval` Quick 평균 `90.2` Platinum / Standard 평균 `84.1` Gold / 105문항 트리거 F1 `1.0000`, `FP=0`).
- AI가 내부 문서에 임의로 붙인 약어(`P1~P4`, `REQ-01` 등)의 단독 사용을 금지하고 쉬운 한글 설명을 병기하도록 했으며, 질문 창에서 '기타'로 되물을 때 확정 보류 후 설명 → 질문 창 재표시 규칙을 추가했습니다.
- 설계 검토 시 실측 전 후속 단계를 검토 제외 범위로 명시하고, 같은 단계에서 2회 연속 반려되거나 지적이 늘어나면 반복 검토를 멈추고 쉬운 한글로 범위 조정 선택지를 제시하도록 `council-protocol.md`를 보완했습니다.
- `council.py`의 T3 기록 검증(`t3-record`)에서 Antigravity가 실행 모델명을 `<모델>-<추론강도>`(예: `gemini-4-neon-high`) 형태로 보고할 때 요청한 모델·추론 강도와 정확히 일치하는 경우만 정상 인식하도록 보완했습니다(다른 강도·접미사는 기존처럼 불일치 차단).
- `install.py`의 `RELEASE_HASHES`에 `1.2.0` 해시 표를 추가해 `v1.2.0` 설치본에서 `install.py all --update`로 바로 업데이트·백업·롤백할 수 있습니다.

## v1.2.0

- 설치본 상태 진단(`--status`), 업데이트 미리보기(`--dry-run`), 백업 및 롤백(`--update`, `--rollback`)을 추가했습니다.
- 105문항 한국어 트리거 평가 도구(`tools/trigger_eval.py`, `tools/trigger_cases.json`)와 Git 추적 누락·ZIP 무결성 검증 도구(`tools/delivery_check.py`, `EVALUATION.md`)를 추가했습니다.
- 사용자 의도와 제외 범위를 검수 항목까지 추적하고, 작업표에서 누락된 요구와 동시 수정 충돌을 확인합니다.
- 변경 위험도 분류, 명령 실행 기록, 검토 상태와 재개 안내를 추가했습니다. 변경분을 전달하지 않는 호출은 기존 단계별 기본값을 유지합니다.
- 2계층 아키텍처로 정리했습니다. `dev-council`만 명시 호출 전용 총괄(`disable-model-invocation: true`)로 유지하고, 나머지 6개 스킬(`reverse-spec`, `build-verify`, `evolve-maintain`, `independent-review`, `project-memory`, `self-improvement`)에서 `dev-council` 최초 설정 강결합을 제거해 독립 실행 가능한 순수 워커로 전환했습니다.
- 7개 스킬의 `SKILL.md`를 한/영 병기 트리거, 입출력 계약, 워크플로, 3단계 응답 예산(Small ≤15줄 / Medium ≤60줄 / Large ≤100줄)과 5항목 감사 푸터, Good/Bad 예시, 트러블슈팅, 자가 점검 구조로 정비했습니다.
- 기존 `resources/` 템플릿을 표준 `references/`(규칙·체크리스트)와 `assets/`(재사용 양식)로 재구성했습니다.
- `build-verify`에 작업 계획 양식, 실패 시험 우선 구현, 원인 우선 디버깅과 세 번 실패 시 설계 재검토, 최종 수정 이후 새로 실행한 결과만으로 완료를 주장하는 규칙, 마무리 선택과 미커밋 파일 보호를 추가했습니다.
- `reverse-spec`이 작업 규모를 먼저 판단해 정보가 충분한 작은 작업은 질문과 양식 없이 진행하고, 사용자 결정과 AI 가정을 구분합니다.
- `independent-review`를 읽기 전용 단일 검토 워커로 순수화하고 검토 관점 배정, 필수·권장·참고 심각도와 판정 기준, 지적 병합과 근거 기반 반영·반박, 분야별 점검표, 보고서 양식을 추가했습니다. 다중 세션 교차 검토는 `dev-council`이 담당합니다.
- 검토 지연을 줄였습니다. `auto` 강도를 위험 신호로 판정하고, 검토 전 자동 시험을 먼저 통과시키며, 반려 시 지적을 모아 한 번에 반영합니다. 사용자가 지정한 강도라도 위험 신호 기준보다 낮으면 사유를 알리고 올립니다(명시적 `light`도 판정 로직 변경·자동 시험 부재면 `strict`). Strict 2차 교차 검토는 그대로 유지합니다.
- `t3-prepare`와 `t3-recheck-prepare`가 좌석마다 검토본 한 개만 둔 전용 폴더와 `file_prompt`를 함께 만듭니다. 큰 검토본을 옮겨 적지 않고 전달할 수 있으며, 기록할 때 파일 해시를 대조한 뒤 사본을 지웁니다.
- 모델이 표시하지 않은 T3 옵션을 넣지 않도록 안내합니다. 복사 설치 검증은 빠진 참조 폴더를 재설치 안내와 함께 보고합니다. `tests/test_skills.py`에 스킬 구조·트리거·워커 독립성·이식성·링크·버전 일치 자동 검사 시험을 추가했습니다.
- 설정 형식과 기존 `prompt` 출력은 바뀌지 않았습니다. 여러 `SKILL.md`와 `references/`·`assets/` 하위 폴더가 추가·변경되었으므로 Antigravity 복사 설치는 v1.1.0과 같은 백업 후 전체 재설치 절차를 따르세요.

## v1.1.0

- T3 활성 공급자와 일회성 설정, 독립 세션 검토·Strict 재검토 및 호스트 제출 기록 검증을 추가했습니다.
- 최초 선택을 네 단계로 분리하고 신규 다중 설정의 기반 모델 중복을 차단합니다. 기존 설정은 유지합니다.
- 로컬 CLI 사전 점검과 custom 설치의 link·copy 레이아웃을 추가했습니다.
- dev-council과 independent-review의 SKILL.md가 바뀌었습니다. Antigravity에서 `install.py antigravity --verify`가 Outdated를 보고하면 앱을 닫고 패키지 7개를 같은 드라이브의 검색 경로 밖으로 폴더째 백업 이동하세요. `install.py antigravity`로 재설치 후 다시 --verify를 실행하세요. 정션 내부를 삭제하지 마세요.

## v1.0.0

첫 정식 배포판입니다. Python 3.11 이상이 필요합니다.

- 7개 스킬로 설계부터 구현, 시험, 유지보수와 인계까지 지원합니다.
- 단일 모델 또는 세 가지 공급자·모델 조합과 검토 수준, 병렬 실행을 설정할 수 있습니다.
- Codex, Claude Code, Antigravity용 설치 및 설치 확인 기능을 제공합니다.
- 초기 개발판 사용자는 setup에서 모델을 다시 선택하세요. 기존 설치는 자동으로 덮어쓰지 않습니다.

## 버전 관리 원칙

호환성이 깨지는 변경은 첫째 자리, 호환되는 기능 추가는 둘째 자리, 수정은 셋째 자리를 올립니다.
배포자는 VERSION과 변경 이력을 함께 갱신하고 테스트 후 해당 커밋에 vX.Y.Z 태그를 붙입니다.
같은 태그로 GitHub Release를 만들고 my-dev-skills.zip과 SHA256SUMS.txt를 첨부합니다. 기존 태그와 배포 파일은 유지합니다.
