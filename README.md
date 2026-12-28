# dev-council

**한 번의 요청으로 설계부터 코드 검증까지.** 원하는 결과와 반드시 지킬 조건을 알려 주세요. 총괄 에이전트가 여섯 전문 모듈 중 필요한 절차를 골라 작업하고, 마지막에는 각 조건을 어떻게 확인했는지 보고합니다.

[![버전](https://img.shields.io/badge/version-2.1.0-blue)](VERSION) ![Python](https://img.shields.io/badge/Python-3.11%2B-3875ae) · [빠른 설치](#빠른-설치) · [작업 순서](#작업-순서) · [다운로드](https://github.com/ChabAlgo/my-dev-skills/releases/tag/v2.1.0) · [변경 이력](CHANGELOG.md)

![예시 요청을 요구사항과 검증 결과로 연결하는 dev-council](docs/dev-council.svg)

## 단독판 바로 받기

[Codex](https://github.com/ChabAlgo/my-dev-skills/releases/download/v2.1.0/dev-council-codex.zip) · [Claude Code](https://github.com/ChabAlgo/my-dev-skills/releases/download/v2.1.0/dev-council-claude.zip) · [Antigravity 및 공용](https://github.com/ChabAlgo/my-dev-skills/releases/download/v2.1.0/dev-council.zip) · [SHA256 확인](https://github.com/ChabAlgo/my-dev-skills/releases/download/v2.1.0/SHA256SUMS.txt)

앱에 맞는 ZIP 하나를 받아 안의 `dev-council` 폴더를 아래 위치에 넣고 새 대화에서 호출하세요. Python 3.11 이상이 필요합니다. 기존 설치가 있다면 먼저 [단독 설치 갱신](#단독-설치-갱신)을 확인하세요.

| 앱 | 설치할 폴더 | 호출 |
|---|---|---|
| Codex | `~/.agents/skills/` | `$dev-council` |
| Claude Code | `~/.claude/skills/` | `/dev-council` |
| Antigravity | `~/.gemini/config/skills/` | [앱 안내](ANTIGRAVITY.md) |

## 가볍게 사용하기

일반 질문·오타는 평소처럼 요청하세요. 설계 결정, 호환성, 독립 검토가 필요하면 앱에 맞게 직접 호출하세요.

- Codex · `$dev-council 기존 저장 형식을 유지해. 복구 방식이 미정이면 구현 전에 먼저 물어봐.`
- Claude Code · `/dev-council 기존 저장 형식을 유지해. 복구 방식이 미정이면 구현 전에 먼저 물어봐.`

- Antigravity 앱 · 새 대화에서 `/dev-council`을 입력하고 목록에서 스킬을 선택한 뒤 요청하세요. [GUI와 CLI 차이](ANTIGRAVITY.md)를 확인하세요.

**현재 소스에서 단독판 만들기** — 기존 7개 설치와 별도로 새 폴더에 생성합니다. 아래에서 하나만 선택하세요. Windows 외에서는 `py -3` 대신 `python3`을 씁니다.

```powershell
py -3 tools/build_single.py out/codex --host codex
py -3 tools/build_single.py out/claude --host claude
py -3 tools/build_single.py out/portable
```

생성된 `dev-council` 폴더에 진입점 하나와 내부 가이드 여섯 개가 들어 있습니다. Codex는 암시적 호출을 끄고 Claude Code는 사용자 직접 호출로 제한하는 설정을 포함합니다. Antigravity 등 공용판은 설명에만 명시하므로 자동 선택 차단을 보장하지 않습니다. 이 옵션은 기존 릴리스 ZIP에 소급 적용되지 않습니다. 기존 설치를 덮어쓰거나 하위 폴더만 삭제하지 마세요. 별도 프로필에서 먼저 확인하세요.

### 단독 설치 갱신

실행 중인 작업을 마친 뒤 신뢰하는 이 소스 폴더에서 앱별로 실행하세요. Python 3.11 이상이 필요합니다. `PIN`에는 **이전 설치 때 별도로 보관한 manifest.json의 SHA256**을 넣습니다. 설치 기록이 없거나 7종 링크 설치라면 실행하지 말고 기존 폴더를 보존하세요. 현재 폴더에서 새로 계산한 값만으로 원본임을 확인할 수 없습니다.

```powershell
py -3 -B -X utf8 tools/refresh_single.py codex --expect PIN
py -3 -B -X utf8 tools/refresh_single.py codex --expect PIN --apply
```

첫 명령은 비교만 합니다. 두 번째는 로컬 소스에서 빌드하고 기존 파일과 링크를 검사한 뒤 변경이 있으면 교체합니다. 실제 적용 명령의 종료 코드가 0일 때만 candidate 값을 다음 PIN으로 보관하세요. Claude Code는 `claude`, Antigravity는 `portable`입니다. 각 앱은 독립적으로 처리하며 원격 조회나 예약 실행은 없습니다.

오류 시 해당 앱의 원본 복원을 시도합니다. 강제 종료나 복원 오류 시 재실행하지 마세요. 출력된 run 폴더의 previous와 현재 설치를 보존하고, 작업 종료 후 이전 PIN과 파일 목록을 확인하세요. 현재 설치를 다른 곳에 보관한 다음 previous를 원래 skills/dev-council 위치로 복사하고 이전 PIN과 파일 해시를 대조하세요. 원본 previous는 유지하세요. 중복 실행 방지용 active 폴더는 실행 중인 갱신이 없고 복구를 확인한 후에만 해제하세요.

#### 개인 PC에서 설정 경로 자동 전달

설정 파일을 이미 만든 경우 아래처럼 갱신하세요. 앱별로 `codex`, `claude`, `portable` 중 하나를 사용합니다. PIN은 해당 앱의 현재 설치 지문입니다.

```powershell
py -3 -B -X utf8 tools/refresh_single.py codex --expect PIN --bind-preview
py -3 -B -X utf8 tools/refresh_single.py codex --expect PIN --bind-preview --apply
```

이제 Codex에서 `$dev-council`, Claude Code와 Antigravity에서 `/dev-council`로 요청하세요. 새 대화에서 적용 여부를 확인하세요. 갱신할 때마다 옵션을 유지해야 합니다. 옵션을 빼고 갱신하면 연결이 해제됩니다.

Windows Antigravity에서 설정 경로 검사에 실패한다면 먼저 개인용 `--snapshot-preview`와 파일 한 개 읽기 규칙을 확인하세요. 자세한 절차는 소스 저장소의 [일반 호출 자동화 안내](ANTIGRAVITY.md)를 참고하세요. 선택 설치하는 개인 훅은 모든 모델 호출에서 시작되며, 명시적으로 호출한 설계·구현 요청에서만 설정 미리보기를 준비합니다. 스킬 갱신 전에 훅을 먼저 제거하세요.

- 로컬 설치본의 SKILL.md에 설치 시 확인한 설정 파일의 절대 경로만 기록합니다. 설정값은 복사하지 않습니다. 개인 경로가 들어간 설치본과 백업은 공유하지 마세요. 배포 ZIP은 원본 소스로만 만드세요.
- `MY_DEV_SKILLS_HOME`의 디렉터리 또는 기본 `~/.my-dev-skills`에 있는 preferences.json을 사용합니다. 사용자 홈 아래 실제 파일만 지원합니다. 상위 링크·정션, 하드 링크, UNC, 상대 경로, 특수문자 등이 있으면 연결을 거부합니다. 한글·공백·밑줄·점·하이픈은 지원합니다.
- 첫 질문 전 현재 프로필이 다르다고 확인되면 현재 경로만 사용합니다. 환경을 읽을 수 없으면 설치 프로필 미리보기로 표시합니다. 이 경우 설정 경로 변경을 감지할 수 없으므로 여러 프로필을 번갈아 쓰는 PC에서는 연결을 해제하세요. 읽기 도구에 따라 설치 이후 링크 교체를 감지하지 못할 수 있습니다. 신뢰하는 개인 폴더에서만 사용하세요.
- 실행에 필요한 실제 경로와 저장값을 검증할 수 없으면 미리보기에서 멈춥니다. 미리보기는 검증이나 실행 권한을 대신하지 않습니다.

Codex CLI가 명시 호출을 일반 텍스트로 처리하면 다음 명령이 출력하는 문장을 그대로 입력하세요. 고정된 사용자 설치 경로 및 PIN을 확인하고 요청문만 출력합니다.

```powershell
py -3 -B -X utf8 tools/refresh_single.py codex --expect PIN --prompt "불량 사진 저장 기능을 설계해줘. 보존 기간은 미정이야."
```

## 빠른 설치

**가장 쉬운 방법은 아래 한 줄을 코딩 에이전트에 붙여넣는 것입니다.** 파일과 터미널을 사용할 수 있는 Codex 기준입니다. Claude Code는 `codex`를 `claude`로, Antigravity는 `antigravity`로 바꾸세요.

```text
https://github.com/ChabAlgo/my-dev-skills.git 의 v2.1.0 태그를 내 홈 아래 새 폴더에 복제하고 Python 3.11 이상으로 install.py codex 실행 후 install.py codex --verify까지 해줘. 기존 설치가 있으면 덮어쓰지 말고 상태만 알려줘.
```

**직접 설치** · Git과 Python 3.11 이상이 있다면 아래 블록을 한 번에 복사하세요. 전체판을 설치해도 평소에는 `$dev-council` 하나만 호출하면 됩니다.

#### Windows PowerShell

```powershell
$dir = Join-Path $HOME 'my-dev-skills-2.1.0'
git clone --depth 1 --branch v2.1.0 https://github.com/ChabAlgo/my-dev-skills.git "$dir"
if ($LASTEXITCODE -eq 0) { py -3 -X utf8 -B "$dir/install.py" codex }
```

<details>
<summary>macOS · Linux 터미널</summary>

```sh
dir="$HOME/my-dev-skills-2.1.0"
git clone --depth 1 --branch v2.1.0 https://github.com/ChabAlgo/my-dev-skills.git "$dir" &&
  python3 -X utf8 -B "$dir/install.py" codex
```

</details>

설치한 폴더는 그대로 두세요. 앱에서 스킬 목록을 새로 읽은 뒤 아래 요청으로 시작하세요. 모델을 선택하는 첫 설정은 검토가 필요할 때 진행됩니다.

```text
$dev-council 현재 프로젝트에서 사용자가 처음 실행하는 경로와 시험 방법을 찾아줘. 파일은 수정하지 마.
```

이미 설치했다면 [업데이트 안내](#업데이트와-이전-버전-복원)를 확인하세요. Git 없이 받으려면 [단독판 ZIP](https://github.com/ChabAlgo/my-dev-skills/releases/download/v2.1.0/dev-council.zip) 또는 [전체판 ZIP](https://github.com/ChabAlgo/my-dev-skills/releases/download/v2.1.0/my-dev-skills.zip) 중 하나만 선택하세요.

## 어디에 강한가요?

| 개발 중 자주 생기는 문제 | dev-council의 처리 방식 |
|---|---|
| 원하는 기능을 아직 말로 정리하기 어렵다 | 기존 코드와 문서를 먼저 확인하고, 결정이 필요한 질문을 보통 1~3개씩 묻습니다. 일괄 답변을 원하면 독립 질문을 묶고, 질문만 원하면 추천을 생략합니다. |
| 새 기능 때문에 기존 동작이 바뀐다 | 바꿀 동작과 유지할 동작을 따로 적고 양쪽의 시험 결과를 확인합니다. |
| 작은 수정에도 검토 비용이 커진다 | 설명은 바로 답합니다. 위험에 따라 검토 강도를 조정하고 엄격 검토는 3인 검토와 2인 교차 확인을 거칩니다. |
| 시험 통과가 실제 요구 충족을 보장하지 않는다 | 요구별로 시험 입력과 실제 결과를 대조하고, 미실행·누락·변경 후 오래된 근거를 구분합니다. |
| 작업이 중간에 끊겼다 | 이전 기록과 현재 변경 상태를 대조해 다시 확인할 범위를 정합니다. |

## 작업 순서

```mermaid
flowchart TD
    A["요청 · 지켜야 할 조건"] --> B{"원하는 결과는?"}
    B -->|설명 또는 조사| C["근거와 한계만 답변"]
    B -->|검토만| D["코드 변경 없이 지적과 판정"]
    B -->|설계 또는 구현| E{"중요한 결정이 남았나?"}
    E -->|예| F["대안과 장단점 비교 · 사용자 결정"]
    E -->|아니요| G["검수 기준 확정"]
    F --> G
    G -->|설계만| H["명세와 검증 계획 전달"]
    G -->|구현 요청| I["구현 · 회귀 시험"]
    I --> J["위험도에 맞춰 독립 검토"]
    J --> K{"요구와 실행 근거 일치?"}
    K -->|결함| I
    K -->|확인 불가| L["미검증 범위와 이유 보고"]
    K -->|예| M["변경 내용과 검증 결과 전달"]
    classDef decision fill:#113452,stroke:#61cbb9,color:#ffffff
    class B,E,K decision
```

배포는 요청한 경우에만 진행합니다. 두 번 연속 반려되면 원인을 재평가합니다. 기존 범위·권한·안전·예산 안에서 기술적 원인을 고치고 새 시험 근거를 확보한 경우 같은 강도로 한 번만 더 검토합니다. 사용자 결정이 필요한 경우에만 질문합니다.

## 설계가 아직 모호할 때

설계가 불명확할 때는 [설계 탐색](skills/reverse-spec/references/discovery.md)과 질문 계산기로 결정 사이의 의존 관계를 확인합니다.

- **브레인스토밍**에서는 다른 접근을 비교하고 추천이 달라지는 조건까지 제시합니다. 화면이나 동선은 예시 그림으로 비교할 수 있습니다.
- **심층 인터뷰**에서는 앞선 선택으로 결정할 수 있는 질문만 묻습니다. 서버에서 로컬로 변경하면 서버 장애 대책 대신 디스크 부족 정책을 확인합니다. 독립적인 결정은 유지합니다.
- **구현 전**에는 설계를 다시 보여 주고 중요한 결정이 맞는지 확인합니다. 이미 확정된 작업은 반복 질문 없이 진행합니다.

[Superpowers의 브레인스토밍](https://github.com/obra/superpowers/blob/main/skills/brainstorming/SKILL.md)과 [Matt Pocock의 grilling](https://github.com/mattpocock/skills/blob/main/skills/productivity/grilling/SKILL.md)을 참고해 기존 인터뷰 절차에 맞게 작성했습니다. 외부 스킬 설치는 필요 없습니다.

## 이렇게 요청하세요

**브레인스토밍** · 구현 전에 방향부터 고르기

> $dev-council 검사 기록 검색 기능을 기획 중이야. 가능한 설계 3가지를 비교하고 추천해 줘. 내가 고르기 전에는 코드를 수정하지 마.

**심층 인터뷰** · 가정과 예외 상황 점검하기

> $dev-council 오프라인 저장 계획에서 빠진 결정을 찾아줘. 내 답에 따라 다음 질문을 정하고, 중복 저장과 복구 실패까지 확인해 줘.

**수정과 검증** · 동작을 보존하면서 개선하기

> $dev-council 중복 저장을 재현해서 고쳐 줘. 기존 파일 이름은 유지하고 수정 전후 시험 결과를 보여줘. 배포는 제외해.

## 상세 가이드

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

<details>
<summary>실행 환경 · 검증 도구 · 요청 작성법</summary>

## 실행 도구

[위험도 분류·검증 기록·상태와 재개](RUNTIME.md)에서 실행 예시를 확인하세요. 검토 준비 시 전체 변경분을 `--diff`로 전달하면 자동 분류 결과와 직접 지정한 검토 강도 중 높은 쪽을 적용합니다. 판정식, PLC, 인터록 등은 엄격 검토 대상입니다. 키워드만으로 사용자 의도나 시험 유무를 확정할 수 없으므로 호스트가 누락된 위험을 확인합니다.

## 원하는 결과를 전달하는 방법

평소 쓰는 말로 요청하세요. 기존 코드와 문서에서 확인할 수 있는 내용은 먼저 조사하고, 결과가 달라지는 결정만 질문합니다. 한 번 정한 조건은 다시 묻지 않습니다.

> $dev-council 불량 이미지를 저장해 줘. 기존 판정은 유지하고 저장이 실패해도 검사는 계속돼야 해.

이 경우 저장 대상과 장애 시 동작을 각각 시험하고, 기존 판정이 바뀌지 않았는지도 확인합니다. 보관 기간처럼 결정되지 않은 조건은 가정과 구분합니다. 검토만 원하면 “코드 수정 없이 검토만”을 덧붙이세요.

- 작은 요청은 결과와 시험 근거만 간단히 보고합니다. 여러 단계 작업은 [사용자 의도 확인과 완료 기준](skills/dev-council/references/intent.md)에 따라 요구별로 진행 상태를 추적합니다.
- **호환성 안내** 1.2에서는 하위 스킬을 직접 호출하면 해당 작업만 수행합니다. 여러 모델의 독립 검토와 교차 검토가 필요하면 `$dev-council`을 명시하세요.
- 사용량이나 시간을 줄이기 위해 필수 요구를 생략하지 않습니다. 계정별 사용량을 읽을 수 없으면 미상으로 표시합니다.

## 실행 환경 선택

| 기능 | T3 Code | 일반 CLI 단독 실행 |
|---|---|---|
| 모델 배정 | 활성 공급자와 모델을 조회해 역할별 동적 할당 | codex, claude, antigravity 중 선택 |
| 실시간 확인 | 호스트에서 하위 작업 진행과 완료 알림 확인 | 터미널에서 실행 폴더와 최종 판정 확인 |
| 격리 | 단일 Git은 worktree, 그 외 shared와 전후 스냅샷 | 임시 폴더와 매번 새 프로세스, 공급자별 도구 제한 |
| 검증 근거 | 호스트가 제출한 기록(host-attested) | CLI 실행 이벤트와 제공되는 세션 기록 |

</details>

<details>
<summary>전체판 수동 설치 · 앱별 경로</summary>

## 다운로드

**전체판 ZIP** 상단의 전체판 ZIP을 받아 장기 보관할 폴더에 압축을 푸세요. PowerShell에서 `Get-FileHash .\my-dev-skills.zip` 결과를 같은 릴리스의 SHA256SUMS.txt와 비교할 수 있습니다. install.py가 있는 폴더에서 설치 명령을 실행하세요.

**Git** 특정 버전을 받으려면 원하는 릴리스 태그로 복제하세요.

```sh
git clone --branch v2.1.0 https://github.com/ChabAlgo/my-dev-skills.git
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

설치는 정션 또는 심볼릭 링크를 사용합니다. 설치 원본 폴더를 유지하고 앱에서 새 세션을 여세요.

</details>

## 업데이트와 이전 버전 복원

<details>
<summary>기존 설치 확인 · 업데이트 · 복구 명령</summary>


Git 사용자는 기존 설치와 별도인 새 복제본에서 원하는 태그로 이동하세요.

    git fetch --tags
    git switch --detach v2.1.0

이전 폴더는 보존하고 원하는 태그의 ZIP을 **새 폴더**에 풀어 실행하세요. 아래 예시는 Antigravity용입니다. 앱에 맞게 대상을 변경하세요.

    py -3 -X utf8 -B install.py antigravity --status
    py -3 -X utf8 -B install.py antigravity --update --dry-run
    py -3 -X utf8 -B install.py antigravity --update
    py -3 -X utf8 -B install.py antigravity --verify

복구 전에는 `--rollback --dry-run`으로 계획을 확인합니다. 롤백은 설치 링크와 폴더를 복구합니다. 원본 파일을 덮어쓰면 옛 내용은 복구되지 않습니다. [백업 선택과 복구 안내](INSTALL-UPDATE.md)를 참고하세요.
### 초기 개발판 또는 Antigravity 재설치

기존 이름 충돌이나 Outdated 오류가 발생하면 다음 순서로 해당 앱만 다시 설치하세요.

1. 앱을 닫고 설치 원본과 개인 수정 파일을 백업합니다. 위 표의 해당 앱 설치 경로에서 이 패키지가 만든 항목만 확인합니다. 출처가 다른 동명 스킬은 그대로 두세요.
2. 같은 드라이브의 스킬 검색 경로 밖에 빈 백업 폴더를 만듭니다. 기존 패키지 항목을 **링크 자체 또는 스킬 폴더 단위로** 그곳으로 옮기세요. 정션 안의 파일을 옮기거나 재귀 삭제하지 마세요.
3. Antigravity라면 원본 폴더에서 아래 두 명령을 실행합니다. 7개 진입 파일과 하위 폴더 연결이 다시 만들어집니다. 다른 앱은 대상 이름을 바꾸세요.

    py -3 -X utf8 -B install.py antigravity
    py -3 -X utf8 -B install.py antigravity --verify

복원 시에는 새 설치 항목을 별도로 옮기고 이전 원본과 백업 항목을 각각 원래 경로로 되돌리세요.

</details>

<details>
<summary>T3 · 모델 설정 · 터미널 · 문제 해결</summary>

## T3에서 사용하기

T3의 Codex에서 사용한다면 `codex` 대상으로 설치합니다. Codex에서는 `$dev-council`, Claude Code와 Antigravity에서는 `/dev-council` 또는 `dev-council`을 명시해 요청하세요(예: “`/dev-council` 로컬 CLI 없이 활성 공급자를 보여주고 Strict 검토해줘”). 호스트가 모델 선택을 확인하고 각 검토를 새 하위 대화에 위임합니다. 스크립트는 자료 준비와 결과 검증을 담당합니다. 비밀과 개인정보는 전송 전에 제외하세요.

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

</details>

<details>
<summary>독립 검토 · CLI · Orca · T3 Code</summary>

## 독립 검토

### CLI

사용자가 전달을 허용한 요구사항, 변경 내용과 테스트 근거를 UTF-8 파일 하나로 준비하세요. 내용은 선택한 공급자로 전송됩니다. 인증 정보와 개인 자료를 제외하세요. Codex 모델 검증에는 로컬 세션 기록이 필요합니다. 검토기는 실행 이벤트를 확인하며 운영체제 수준의 격리는 별도입니다.

    py -3 -X utf8 -B skills/dev-council/scripts/council.py run --stage build-verify --packet review.txt --level strict

| 수준 | 1차 | 2차 |
|---|---|---|
| auto (권장) | 호스트가 변경 위험 신호로 light·standard·strict 중 하나를 정해 전달합니다. auto를 그대로 넘기면 reverse-spec은 standard, 나머지는 strict입니다. | 선택된 강도에 따름 |
| light | 메인 1회 | 없음 |
| standard | 메인과 서브 1명 | 없음 |
| strict | 메인과 서브 2명 | 서브 2명 재검토 |

단일 모델에서도 각 검토를 새 CLI 프로세스로 실행합니다. 같은 모델은 같은 오류를 놓칠 수 있어 실제 회귀 시험과 함께 판단합니다. 검토 대상은 제출 파일입니다. 작업 트리와의 일치는 통합 담당자가 확인합니다.

첫 출력에 표시된 실행 폴더에 의견이 저장됩니다. 종료 코드 3이면 세 의견을 취합해 summary.txt로 저장하고 다음을 실행합니다.

    py -3 -X utf8 -B skills/dev-council/scripts/council.py recheck --run-dir "실행 폴더" --summary summary.txt

run과 recheck의 종료 코드 0은 검토 통과, 1은 반려, 2는 오류입니다. 후보 변경이나 실패가 있으면 새 실행을 시작합니다. 로컬 해시 기록은 신뢰할 수 있는 개인 폴더에서 사용하세요.

### Orca

Orca에서 Codex 또는 Claude Code의 기존 설치를 사용합니다. 조율 세션에서 `$dev-council Orca로 현재 변경을 검토해줘`라고 요청하세요.
[Orca 설정과 실행 방법](skills/dev-council/references/orca.md)에서 워커별 모델·강도 지정, 결과 기록, 재검토를 확인할 수 있습니다.
로컬에서 검토 파일을 함께 읽는 환경을 대상으로 합니다. 실제 Orca 연결은 별도 확인이 필요합니다.

### T3 Code

호스트가 `council.py t3-prepare`로 받은 각 좌석의 prompt와 target을 새 작업에 전달하고 `t3-record`로 응답을 기록합니다. RECORDED는 일부 좌석만 완료된 상태입니다. Strict 1차 통과 후 `t3-recheck-prepare`와 `t3-recheck-record`로 두 명이 다시 검토합니다. 호스트는 검토 인원에서 제외합니다. 검토본이 크면 각 좌석의 file_prompt로 좌석 전용 폴더의 검토본 파일을 읽게 할 수 있고, 기록할 때 파일 해시를 다시 확인합니다. [입력 JSON과 전체 명령](skills/dev-council/references/council-protocol.md)을 참고하세요. 실제 모델을 관측하지 못한 경우에는 그 한계를 보고합니다.

</details>

## 스킬 구성 및 검증

[총괄](skills/dev-council/SKILL.md) · [설계](skills/reverse-spec/SKILL.md) · [구현](skills/build-verify/SKILL.md) · [유지보수](skills/evolve-maintain/SKILL.md) · [검토](skills/independent-review/SKILL.md) · [인계](skills/project-memory/SKILL.md) · [개선](skills/self-improvement/SKILL.md)

구현 분배, 인계, 회귀 시험과 개선 후보 관리는 호스트가 각 스킬 지침에 따라 수행합니다. `dev-council`은 명시 호출 전용 총괄(3개 앱 모두 노출되도록 `description`으로만 명시 호출 제한)이며 나머지 6개 스킬은 독립 실행 가능한 순수 워커로 동작합니다. 세부 규칙(`references/`)과 재사용 양식(`assets/`)은 필요할 때만 읽도록 분리했습니다: [작업 계획](skills/build-verify/assets/plan-template.md) · [원인 우선 디버깅](skills/build-verify/references/debugging.md) · [검토 관점과 지적 처리](skills/independent-review/references/review-guide.md) · [분야별 점검표](skills/independent-review/references/domain-checks.md) · [감사 푸터 양식](skills/dev-council/assets/audit-footer-template.md). CLI 자동화 범위는 설정, 검토, 설치입니다. 초기판의 자동 대체 및 임의 명령 프리셋은 제거했습니다.

    py -3 -X utf8 -B -m unittest discover -s tests
    py -3 -X utf8 -B skills/dev-council/scripts/council.py self-test

`tests/test_skills.py`는 스킬 폴더와 설치 목록 일치, `SKILL.md` 머리말·트리거·8 KB 이하 크기, 총괄/워커 역할 경계, 하네스 이식성, `references/`·`assets/` 표준 구조, 내부 상대 링크·교차 참조, README 내부 링크, `VERSION`·배지·변경 이력의 버전 일치를 검사합니다. 105문항 트리거 평가와 배포·ZIP 누락 검증은 [평가 및 배포 무결성 안내](EVALUATION.md)를 참고하세요.

## 참고한 프로젝트

v1.2.0의 작업 계획, 시험 우선 구현, 원인 우선 디버깅, 완료 전 실행 증거, 검토 반영 방식은 [obra/superpowers](https://github.com/obra/superpowers)(MIT, 522986d)를, 검토 관점 배정·지적 병합·심각도 기준·분야별 점검과 스킬 구조 자동 검사는 [wshobson/agents](https://github.com/wshobson/agents)(MIT, ec7a90c)를 참고해 우리 절차에 맞게 다시 썼습니다. 원문을 복사하지 않았으며 앱별 변환기와 플러그인 체계는 포함하지 않았습니다.

[MIT License](LICENSE)

## 단일 스킬로 사용하기

단독판 ZIP은 안에 든 `dev-council` 폴더를 Codex의 `~/.agents/skills/` 또는 Claude Code의 `~/.claude/skills/`에 넣으세요. 같은 이름의 기존 폴더를 덮어쓰지 마세요.

기존 7개 설치를 유지하는 경우에도 `$dev-council` 하나로 요청할 수 있습니다.
별도 배포본이 필요하면 저장소에서 `py -3 -X utf8 -B tools/build_single.py ../bundle`을 실행하세요.
생성된 `../bundle/dev-council` 한 폴더에 여섯 보조 모듈과 실행기가 들어갑니다. 기존 dev-council과 같은 앱에 중복 등록하지 마세요.
빈 스킬 경로에서 사용하고 업데이트는 새 폴더에 빌드하세요. 기존 7종용 install.py 업데이트 대상과 분리합니다.
실행 예시는 [상황별 안내](skills/dev-council/references/workflow.md)와 [완료 기준](skills/dev-council/references/intent.md)을 참고하세요.
