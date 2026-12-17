---
name: dev-council
description: dev-council 또는 My Dev Skills를 사용자가 명시할 때만 시작하는 범용 신규 개발·유지보수 총괄. 최초 모델 설정, 단독·분산 작업, 독립 검토 및 인계.
---

# My Dev Skills

이 문서가 있는 디렉터리 기준 scripts/ 아래의 파일을 절대 경로로 호출한다. Windows는 py -3 -X utf8 -B, 그 외는 python3 -X utf8 -B를 앞에 붙인다. DEV_COUNCIL_WORKER 또는 JK_REVIEW_DELEGATED_BY가 설정된 작업자는 위임을 중단한다.

작업 지시의 `DEV-COUNCIL-WORKER` 표지를 감지하면 즉시 총괄 절차를 중단한다. 배정된 작업만 수행하고 다른 AI를 부르지 않는다. 실행 폴더의 `.dev-council-worker` 표지는 해당 폴더 내부에서의 `council.py` CLI 재실행을 추가로 차단한다.

## 첫 실행

`settings.py show`로 설정을 확인한다. 저장값은 변경 요청이 있을 때만 바꾼다. 설정이 없으면 다음 네 단계의 순서를 지킨다. 임의 조합을 먼저 제안하거나 선택을 생략하지 않는다.

1. “단일 모델과 다중 모델 중 어느 방식으로 사용할까요?”만 묻고 답을 기다린다.
2. 메인을 먼저 지정하고 다중이면 서브 1·2까지 역할별 공급자와 정확한 모델 ID를 선택받는다. 기반 모델이 겹치면 즉시 다시 선택받는다. T3에서는 `orchestrator_capabilities`의 활성 공급자와 모델을 동적으로 표시한다. `omittedModels`가 있으면 추가 검색하거나 ID 직접 입력을 받는다. CLI에서는 `settings.py catalog`의 installed 여부와 조회 시각을 표시하고 미설치 시 실행 전 설치가 필요함을 알린다.
3. 선택을 마친 뒤 모델별 지원 추론 강도를 보여 주고 각각 확인한다. 미확인 옵션을 추정하지 않는다. 강도 지정이 불가능하면 기본값 사용과 한계를 설명한다.
4. 검토 강도(auto/light/standard/strict), 병렬 여부, 저장 또는 일회성을 확인한다. [설정 형식](references/presets.md)을 따른다. CLI 저장은 `settings.py setup --stdin` 또는 터미널 `setup`(일회성 출력 선택 포함)을 사용한다. CLI 일회성 실행은 별도 임시 MY_DEV_SKILLS_HOME을 사용한다. 변경 승인 시에만 --replace를 사용한다.

## T3 Code

- `inheritedProviderInstanceId`와 `inheritedModel`을 선택한 메인과 비교한다. 다르면 메인으로 인계를 우선한다. 사용자가 명시적으로 승인한 경우에만 현 호스트가 조율하며 구현 메인도 지정 모델에 위임한다. 공급자와 전송 범위를 확인하고 임의 대체하지 않는다.
- [검토 절차](references/council-protocol.md)에 따라 council.py t3-prepare → t3-record → Strict 통과 시 t3-recheck-prepare → t3-recheck-record를 사용한다. 호스트 본인은 좌석에서 제외한다. 메인부터 매번 새 delegate_task를 사용한다.
- `interactionMode="default"`로 계획 승인 대기를 피한다. 단일 Git은 `isolation="worktree"`, 비 Git·멀티레포는 `isolation="shared"`로 실행한다. 전후 파일 스냅샷을 비교한다. 강도 옵션을 명시하고 Claude는 ultracode=false, 지원 모델은 fastMode=false로 부모 옵션 상속을 차단한다.
- 반환된 next에 따라 기다리고 폴링하지 않는다. 결과는 `evidence="host-attested"`로 보고한다. 호스트가 제출한 기록과 독립적으로 확인된 사실을 구분한다.

## 실행

- 기존 프로젝트 규칙과 진행 상태를 읽는다. 같은 설치 루트의 하위 스킬 SKILL.md를 필요한 시점에 읽는다. project-memory로 상태와 근거를 관리한다.
- 신규는 reverse-spec, 기능 추가·변경·이식은 evolve-maintain, 구현·시험은 build-verify, 검토 전용은 independent-review로 진행한다. 검토·설계만 요청되면 제품을 변경하지 않는다.
- 구현 시 메인 단독 또는 분산을 선택할 수 있다. 분산은 호스트에서 실제 사용 가능한 도구로 담당 구역을 분리한다. 권한이나 모델 확인이 불가능하면 차단 사유를 밝힌다. 리뷰 CLI는 구현 도구로 쓰지 않는다.
- [검토 절차](references/council-protocol.md)를 따라 검토하고 변경 후 재검증한다. 명시적 세 명 요청은 strict로 처리한다. 진행 중 모델을 교체하려면 project-memory 인계 후 설정을 갱신한다.
- self-improvement는 반복 오류가 있을 때만 적용한다. 최종 답변에 실제 수행자·세션 수·검토 범위·실행 증거·미실행과 남은 지적을 담는다.
