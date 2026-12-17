# My Dev Skills

[![버전](https://img.shields.io/badge/version-1.1.0-blue)](VERSION) [![Python](https://img.shields.io/badge/Python-3.11%2B-green)](https://www.python.org/)

[최신 ZIP 다운로드](https://github.com/ChabAlgo/my-dev-skills/releases/latest/download/my-dev-skills.zip) · [버전별 다운로드](https://github.com/ChabAlgo/my-dev-skills/releases) · [변경 이력](CHANGELOG.md) · [현재 버전](VERSION)

Codex, Claude Code, Antigravity에서 요구사항 정리부터 구현·검증·유지보수까지 이어가는 개인용 스킬 모음입니다. 프로젝트마다 기존 명세와 테스트를 재사용합니다. Python 3.11 이상이 필요합니다. T3 Code에서는 활성 공급자에 위임할 수 있고, 터미널 단독 실행에는 선택한 CLI 설치와 로그인이 필요합니다. 실제 검토 호출은 각 계정의 사용량을 소비합니다.

| 하고 싶은 일 | 사용할 스킬 |
|---|---|
| 작업 순서와 모델 선택 관리 | dev-council |
| 요구사항과 합격 기준 작성 | reverse-spec |
| 구현과 테스트 | build-verify |
| 기존 기능 변경과 회귀 확인 | evolve-maintain |
| 변경 사항 독립 검토 | independent-review |
| 다음 세션에 결정과 남은 작업 전달 | project-memory |
| 반복 오류의 개선안 비교 | self-improvement |

## 실행 환경 선택

| 기능 | T3 Code | 일반 CLI 단독 실행 |
|---|---|---|
| 모델 배정 | 활성 공급자와 모델을 조회해 역할별 동적 할당 | codex, claude, antigravity 중 선택 |
| 실시간 확인 | 호스트에서 하위 작업 진행과 완료 알림 확인 | 터미널에서 실행 폴더와 최종 판정 확인 |
| 격리 | 단일 Git은 worktree, 그 외 shared와 전후 스냅샷 | 임시 폴더와 매번 새 프로세스, 공급자별 도구 제한 |
| 검증 근거 | 호스트가 제출한 기록(host-attested) | CLI 실행 이벤트와 제공되는 세션 기록 |

## 다운로드

**ZIP** 상단의 최신 ZIP을 받아 장기 보관할 폴더에 압축을 푸세요. PowerShell에서 `Get-FileHash .\my-dev-skills.zip` 결과를 같은 릴리스의 SHA256SUMS.txt와 비교할 수 있습니다. install.py가 있는 폴더에서 설치 명령을 실행하세요.

**Git** 특정 버전을 받으려면 원하는 릴리스 태그로 복제하세요.

```sh
git clone --branch v1.1.0 https://github.com/ChabAlgo/my-dev-skills.git
cd my-dev-skills
```

## 설치

저장소를 계속 유지할 위치에 내려받고 루트에서 실행합니다. Windows PowerShell 예시입니다.

    py -3 -X utf8 -B install.py all
    py -3 -X utf8 -B install.py all --verify

한 앱만 설치하려면 all 대신 codex, claude, antigravity를 지정합니다. Codex 프로젝트 한 곳의 .agents/skills에 연결하려면 install.py workspace "프로젝트 경로"를 사용합니다. macOS와 Linux에서는 python3 -X utf8 -B install.py all을 사용합니다. 실제 검증 환경은 Windows입니다.

다른 앱에는 이미 존재하는 로컬 스킬 폴더의 절대 경로를 지정하세요. `--layout` 옵션은 `custom` 대상 전용이며 기본 `auto`는 일반 경로에서 `link`를 사용합니다. 루트 링크를 읽지 못하는 앱에는 `--layout copy`를 선택하세요. `copy`는 `SKILL.md`만 복사하고 하위 폴더는 연결하므로 설치 원본을 유지해야 합니다. UNC, 정션·심볼릭 링크 루트, 번들과 겹치는 경로, 내장 설치 경로(상·하위 포함)는 `custom`에서 거부합니다.

```powershell
py -3 -X utf8 -B install.py codex
py -3 -X utf8 -B install.py claude
py -3 -X utf8 -B install.py antigravity
py -3 -X utf8 -B install.py workspace "C:\Projects\Demo"
py -3 -X utf8 -B install.py custom "D:\App\skills" --layout link
py -3 -X utf8 -B install.py custom "D:\Other\skills" --layout copy
.\install.ps1 -Target custom -WorkspacePath "D:\Other\skills" -Layout copy -Verify
```

각 줄은 독립적인 예시입니다. macOS·Linux에서는 `sh install.sh all` 또는 `sh install.sh custom "/opt/app/skills" --layout copy`를 사용하세요. 확인할 때는 설치와 같은 대상·레이아웃에 --verify를 추가합니다.

| 앱 | 사용자 설치 경로 |
|---|---|
| Codex | ~/.agents/skills |
| Claude Code | ~/.claude/skills |
| Antigravity | ~/.gemini/config/skills |

설치는 Windows 정션 또는 심볼릭 링크를 만듭니다. Antigravity는 검색을 위해 실제 디렉터리에 SKILL.md를 복사하고 하위 폴더를 연결합니다. 업데이트 후 이 파일이 달라지면 --verify가 알려줍니다. 이때 아래 재설치 절차에 따라 패키지 7개 폴더를 검색 경로 밖으로 백업 이동한 뒤 재설치하세요. 기존 이름이 있으면 설치 전에 중단합니다. 저장소를 이동하면 연결이 끊깁니다. 업데이트는 현재 위치에서 검토한 버전을 적용하고 --verify로 확인합니다. 설치된 앱에서는 새 세션을 열어 스킬 목록을 확인합니다.

## 업데이트와 이전 버전 복원

Git 사용자는 설치 원본에서 로컬 수정 사항을 먼저 백업하고 아래 마지막 명령의 태그를 원하는 버전으로 바꾸세요.

```sh
git status --short
git fetch --tags
git tag --list --sort=-v:refname
git switch --detach v1.1.0
```

이전 버전으로 복원하려면 마지막 명령에서 `v1.0.0` 등 이전 태그를 지정하세요. 개인 설정과 대상 파일도 해당 버전의 백업을 보관하세요.

ZIP 사용자는 앱을 닫고 기존 원본 폴더를 백업한 뒤 새 ZIP의 내용을 기존 경로에 배치하세요. 복원할 때도 백업을 같은 경로에 놓습니다.

변경 후 설치할 때 선택한 대상으로 다시 검증하세요. Codex만 설치했다면 `py -3 -X utf8 -B install.py codex --verify`를 실행합니다. 검증 후 앱에서 새 세션을 시작하세요.

### 초기 개발판 또는 Antigravity 재설치

기존 이름 충돌이나 Outdated 오류가 발생하면 다음 순서로 해당 앱만 다시 설치하세요.

1. 앱을 닫고 설치 원본과 개인 수정 파일을 백업합니다. 위 표의 해당 앱 설치 경로에서 이 패키지가 만든 항목만 확인합니다. 출처가 다른 동명 스킬은 그대로 두세요.
2. 같은 드라이브의 스킬 검색 경로 밖에 빈 백업 폴더를 만듭니다. 기존 패키지 항목을 **링크 자체 또는 스킬 폴더 단위로** 그곳으로 옮기세요. 정션 안의 파일을 옮기거나 재귀 삭제하지 마세요.
3. Antigravity라면 원본 폴더에서 아래 두 명령을 실행합니다. 7개 진입 파일과 하위 폴더 연결이 다시 만들어집니다. 다른 앱은 대상 이름을 바꾸세요.

    py -3 -X utf8 -B install.py antigravity
    py -3 -X utf8 -B install.py antigravity --verify

복원 시에는 새 설치 항목을 별도로 옮기고 이전 원본과 백업 항목을 각각 원래 경로로 되돌리세요.

## T3에서 사용하기

T3의 Codex에서 사용한다면 codex 대상으로 설치합니다. T3에 “dev-council로 로컬 CLI 없이 활성 공급자를 보여주고 Strict 검토해줘”라고 요청하세요. 호스트가 모델 선택을 확인하고 각 검토를 새 하위 대화에 위임합니다. 스크립트는 자료 준비와 결과 검증을 담당합니다. 비밀과 개인정보는 전송 전에 제외하세요.

## 처음 시작하기

Codex에서 `$dev-council`, Claude Code와 Antigravity에서 `/dev-council`을 선택해 작업을 요청하세요.

- 신규 개발 — “주문 관리 프로그램을 만들고 싶어. 장단점과 추천안을 제시하면서 명세부터 정리해줘.”
- 유지보수 — “이 버그를 재현하고 수정 전후 결과를 비교해줘.”
- 검토 전용 — “이번 변경을 Strict로 검토하고 지적만 정리해줘.”
- 인계 — “현재 결정과 남은 시험을 기록해줘.” 다음 세션에서 “기존 작업 이어서 진행해줘.”

처음에는 임의 추천 없이 네 단계로 선택합니다.

1. 단일 모델 또는 다중 모델을 선택합니다.
2. 메인 공급자와 모델을 지정합니다. 다중이면 서로 다른 기반 모델로 서브 두 명까지 정합니다. T3에서 목록이 생략된 모델은 검색하거나 ID를 직접 입력합니다.
3. 선택한 모델별로 지원되는 추론 강도를 고릅니다.
4. 검토 강도와 병렬 여부를 정하고 저장할지 이번에만 쓸지 확인합니다.

“기본 모델 설정 변경해줘”로 다시 선택하세요. 기존 v1.0.0 설정은 그대로 읽습니다. 같은 기반 모델이 여러 공급자에 걸쳐 있으면 경고하며 새로 저장할 때는 다른 모델을 선택해야 합니다.

## 터미널 사용

아래 명령은 저장소 루트에서 실행합니다.

    py -3 -X utf8 -B skills/dev-council/scripts/council.py detect
    py -3 -X utf8 -B skills/dev-council/scripts/settings.py catalog
    py -3 -X utf8 -B skills/dev-council/scripts/settings.py setup
    py -3 -X utf8 -B skills/dev-council/scripts/settings.py show

명시적 설정 변경에는 setup --replace를 씁니다. 비대화형 입력은 agents.config.json의 MODEL_ID를 개인 사본에서 수정한 후 setup --stdin으로 전달합니다. 다중 모델 형식은 [설정 예시](skills/dev-council/references/presets.md)를 참고하세요. 예시는 자동 실행되지 않습니다. 모델 목록은 Codex 로컬 캐시와 agy models를 활용합니다. Claude와 목록에 없는 모델은 정확한 ID를 입력합니다. 강도 default는 공급자 기본값입니다. 사용 모델은 실제 호출에서 확인합니다.

개인 설정과 검토 기록은 ~/.my-dev-skills 아래에 둡니다. MY_DEV_SKILLS_HOME으로 절대 경로를 지정할 수 있습니다. PATH에서 CLI를 찾지 못하면 개인 폴더의 providers.json에 codex, claude, antigravity 키로 실행 파일의 절대 경로를 지정합니다. 환경 변수 CODEX_CLI_PATH, CLAUDE_CLI_PATH, ANTIGRAVITY_CLI_PATH가 우선합니다. Windows는 .exe가 필요합니다.

## 문제 해결

| 상황 | 동작과 해결 방법 |
|---|---|
| 지원 CLI 미설치 | 첫 검토 전에 중단합니다. CLI 설치와 로그인 후 detect로 확인하세요. |
| 로컬 미지원 공급자 | 설정은 저장할 수 있습니다. T3에서 활성 공급자로 위임하세요. |
| 목록이 비거나 오래됨 | 설치와 모델 접근 권한은 별개입니다. 정확한 ID와 지원 강도를 확인하세요. |
| T3 설정 해시 불일치 | 설정과 대상의 순서를 다시 확인하고 [대상 저장 절차](skills/dev-council/references/presets.md)로 갱신하세요. |
| Antigravity Outdated | [백업 후 재설치](#초기-개발판-또는-antigravity-재설치)를 따르세요. copy 설치도 같은 절차입니다. |

Windows에서는 .cmd와 .ps1 실행 래퍼를 지원하지 않습니다. 네이티브 .exe의 절대 경로를 사용하세요. 예를 들어 PowerShell에서 `$env:CODEX_CLI_PATH = 'C:\Tools\codex.exe'`를 지정하거나 providers.json에 `{"codex":"C:/Tools/codex.exe"}`를 저장하세요. JSON 오류가 나면 큰따옴표와 경로 구분자를 확인하세요. 로컬 실행 파일이 없으면 T3에서 `setup --catalog-mode t3 --stdin`과 `save-t3-targets --stdin`으로 설정합니다. T3에서는 로컬 모델 목록을 조회하지 않습니다.

## 독립 검토

### CLI

사용자가 전달을 허용한 요구사항, 변경 내용과 테스트 근거를 UTF-8 파일 하나로 준비하세요. 내용은 선택한 공급자로 전송됩니다. 인증 정보와 개인 자료를 제외하세요. Codex 모델 검증에는 로컬 세션 기록이 필요합니다. 검토기는 실행 이벤트를 확인하며 운영체제 수준의 격리는 별도입니다.

    py -3 -X utf8 -B skills/dev-council/scripts/council.py run --stage build-verify --packet review.txt --level strict

| 수준 | 1차 | 2차 |
|---|---|---|
| auto (권장) | 스크립트 기본값은 reverse-spec에서 standard, 나머지는 strict | 선택된 강도에 따름 |
| light | 메인 1회 | 없음 |
| standard | 메인과 서브 1명 | 없음 |
| strict | 메인과 서브 2명 | 서브 2명 재검토 |

단일 모델에서도 각 검토를 새 CLI 프로세스로 실행합니다. 같은 모델은 같은 오류를 놓칠 수 있어 실제 회귀 시험과 함께 판단합니다. 검토 대상은 제출 파일입니다. 작업 트리와의 일치는 통합 담당자가 확인합니다.

첫 출력에 표시된 실행 폴더에 의견이 저장됩니다. 종료 코드 3이면 세 의견을 취합해 summary.txt로 저장하고 다음을 실행합니다.

    py -3 -X utf8 -B skills/dev-council/scripts/council.py recheck --run-dir "실행 폴더" --summary summary.txt

run과 recheck의 종료 코드 0은 검토 통과, 1은 반려, 2는 오류입니다. 후보 변경이나 실패가 있으면 새 실행을 시작합니다. 로컬 해시 기록은 신뢰할 수 있는 개인 폴더에서 사용하세요.

### T3 Code

호스트가 `council.py t3-prepare`로 받은 각 좌석의 prompt와 target을 새 작업에 전달하고 `t3-record`로 응답을 기록합니다. RECORDED는 일부 좌석만 완료된 상태입니다. Strict 1차 통과 후 `t3-recheck-prepare`와 `t3-recheck-record`로 두 명이 다시 검토합니다. 호스트는 검토 인원에서 제외합니다. [입력 JSON과 전체 명령](skills/dev-council/references/council-protocol.md)을 참고하세요. 실제 모델을 관측하지 못한 경우에는 그 한계를 보고합니다.

## 스킬 구성 및 검증

[총괄](skills/dev-council/SKILL.md) · [설계](skills/reverse-spec/SKILL.md) · [구현](skills/build-verify/SKILL.md) · [유지보수](skills/evolve-maintain/SKILL.md) · [검토](skills/independent-review/SKILL.md) · [인계](skills/project-memory/SKILL.md) · [개선](skills/self-improvement/SKILL.md)

구현 분배, 인계, 회귀 시험과 개선 후보 관리는 호스트가 각 스킬 지침에 따라 수행합니다. CLI 자동화 범위는 설정, 검토, 설치입니다. 초기판의 자동 대체 및 임의 명령 프리셋은 제거했습니다.

    py -3 -X utf8 -B -m unittest discover -s tests
    py -3 -X utf8 -B skills/dev-council/scripts/council.py self-test

[MIT License](LICENSE)
