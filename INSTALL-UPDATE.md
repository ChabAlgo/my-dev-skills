# 설치 상태 확인·업데이트·롤백

이전 버전(v1.0.0, v1.1.0)을 설치한 사용자가 새 버전으로 안전하게 옮기는 절차입니다. 설치기는 기존 설치를 덮어쓰거나 지우지 않습니다. 이전 설치는 백업 폴더로 이동하고, 문제가 생기면 그대로 되돌립니다. Python 3.11 이상 표준 라이브러리만 사용합니다.

## 빠른 순서

새 버전을 **새 폴더**에 압축 해제한 뒤, 그 폴더에서 실행하세요. 이전 압축 해제 폴더는 롤백할 수 있도록 지우지 말고 그대로 두세요.

    py -3 -X utf8 -B install.py all --status
    py -3 -X utf8 -B install.py all --update --dry-run
    py -3 -X utf8 -B install.py all --update
    py -3 -X utf8 -B install.py all --verify

업데이트 전에 Codex, Claude Code, Antigravity 앱을 닫으세요. 앱이 스킬 폴더를 사용 중이면 이동에 실패할 수 있습니다. 이때는 아무것도 바뀌지 않은 상태로 복구됩니다. 업데이트 후에는 앱에서 새 세션을 열어 스킬 목록을 확인하세요.

한 앱만 처리하려면 `all` 대신 `claude`, `codex`, `antigravity`를 지정합니다. `workspace "프로젝트 경로"`와 `custom "경로" --layout link|copy`도 같은 옵션을 지원합니다. custom은 설치할 때 쓴 레이아웃을 그대로 지정하세요. macOS·Linux에서는 `python3 -X utf8 -B install.py ...` 또는 `sh install.sh ...`를 사용합니다. PowerShell에서는 `.\install.ps1 antigravity -Update -DryRun`처럼 -Status, -Update, -Rollback, -Backup, -DryRun 스위치를 사용할 수 있습니다.

## --status (읽기 전용)

앱마다 7개 스킬의 상태와 남아 있는 업데이트 백업을 보여 줍니다. 파일을 만들거나 바꾸지 않습니다.

| 상태 | 뜻 | --update 처리 |
|---|---|---|
| `current` | 이 번들과 같은 설치 | 그대로 둠 |
| `outdated` | 알려진 원본(v1.0.0·v1.1.0 또는 이 번들)과 해시가 일치하는 이전 설치 | 백업 후 새로 설치 |
| `broken` | 대상 폴더가 사라진 링크 | 링크 자체를 백업 후 새로 설치 |
| `missing` | 설치 안 됨 | 같은 앱에 다른 스킬이 설치되어 있으면 새로 설치 |
| `modified` | 원본과 다른 파일, 추가된 파일 또는 예상하지 못한 링크가 있음 | **전체 중단** |
| `foreign` | 이 설치기가 만들지 않은 형태(링크 자리의 실제 폴더, SKILL.md 없음 등) | **전체 중단** |

## 원본 해시 검증

`install.py`에는 v1.0.0과 v1.1.0 배포 파일 전체의 SHA-256이 들어 있습니다. 실행 중인 번들의 파일 해시도 알려진 원본으로 함께 사용합니다. 줄바꿈은 CRLF를 LF로 바꾼 뒤 비교하므로 ZIP 설치와 git 설치 모두 같은 원본으로 인식합니다.

- Claude·Codex·workspace(링크 설치)는 링크가 가리키는 폴더의 모든 파일을 검사합니다.
- Antigravity·copy 설치는 복사된 SKILL.md와 하위 폴더 링크가 가리키는 파일을 검사합니다.
- `__pycache__`와 `.pyc`는 무시합니다.

한 곳이라도 `modified` 또는 `foreign`이면 **아무것도 바꾸지 않고** 해당 경로와 이유를 출력한 뒤 종료 코드 1로 끝납니다. 수정한 스킬은 직접 다른 곳에 보관하거나 검색 경로 밖으로 옮긴 뒤 다시 실행하세요. 강제로 덮어쓰는 옵션은 없습니다.

## --update

1. 모든 대상을 먼저 검사합니다. 하나라도 보호 대상이면 중단합니다.
2. 앱별 스킬 폴더 옆에 백업 폴더 `my-dev-skills-backups/update-<시각>/`을 만들고 `backup.json`을 기록합니다.
   - 예: `~/.claude/my-dev-skills-backups/`, `~/.agents/my-dev-skills-backups/`, `~/.gemini/config/my-dev-skills-backups/`
   - 스킬 폴더 바깥이라 앱이 스킬로 읽지 않습니다. 같은 드라이브라서 복사 없이 이름만 바꿔 옮깁니다.
3. `current`가 아닌 기존 항목(링크 또는 Antigravity 실제 폴더)을 백업 폴더의 `previous/` 아래로 **이동**합니다. 링크가 가리키는 원본 파일은 건드리지 않습니다.
4. 새 번들로 설치하고 앱의 7개 스킬 전체를 `--verify`와 같은 기준으로 검증합니다.
5. 모든 앱이 성공하면 `backup.json`에 `complete`와 새로 만든 항목의 형태를 기록합니다.

중간에 하나라도 실패하면, 이번 실행에서 만든 항목만 지우고 이동한 항목을 원래 자리로 되돌립니다. 앞서 성공한 앱도 함께 되돌립니다. 백업 기록은 `failed`로 남고 롤백 대상에서 빠집니다. `--dry-run`을 붙이면 처리할 항목만 출력합니다.

### 구버전 Antigravity: resources → assets

v1.0.0·v1.1.0의 Antigravity 설치는 실제 폴더에 SKILL.md를 복사하고 `resources/`, `references/`, `scripts/`를 정션으로 연결했습니다. v1.2.0은 `resources/`를 `references/`와 `assets/`로 나눴습니다. `--status`는 이 차이를 `이전 버전 링크 resources`와 `새 링크 필요 assets`로 표시합니다.

`--update`는 스킬 폴더 전체를 정션째 백업으로 옮긴 뒤, `SKILL.md`, `assets`, `references`(dev-council은 `scripts`도) 구성으로 새로 만듭니다. 새 압축을 이전 폴더 위에 덮어 풀었고 `resources/`를 지운 경우에는 끊어진 `resources` 정션이 생깁니다. 이 정션은 내용이 없으므로 `outdated`로 보고 그대로 백업합니다. 정션 내부는 삭제하지 않습니다.

## --rollback

    py -3 -X utf8 -B install.py all --rollback --dry-run
    py -3 -X utf8 -B install.py all --rollback
    py -3 -X utf8 -B install.py antigravity --rollback --backup update-20261217-101500-000000

앱마다 `complete` 상태인 가장 최근 업데이트를 되돌립니다. `--backup`을 쓰면 지정한 백업 폴더를 되돌립니다.

- 업데이트가 만든 항목이 기록과 정확히 같을 때만 진행합니다. 그 사이에 SKILL.md를 고쳤거나, 파일을 추가했거나, 다시 설치했다면 아무것도 바꾸지 않고 중단합니다.
- 현재 항목은 지우지 않고 같은 백업 폴더의 `replaced-<시각>/`로 옮깁니다. 그다음 `previous/`의 이전 항목을 원래 자리로 되돌립니다.
- 중간에 실패하면 업데이트 직후 상태로 되돌리고, 백업 기록은 다시 `complete`로 둡니다.

롤백은 설치 항목(링크·복사 폴더)을 되돌립니다. 링크가 가리키던 이전 압축 해제 폴더의 내용은 되돌리지 않습니다. 새 버전을 이전 폴더 위에 덮어 풀었다면 롤백 후에도 링크는 그 폴더의 새 내용을 가리킵니다. 이런 이유로 새 버전은 새 폴더에 풀기를 권장합니다.

## 수동 복구

업데이트나 롤백 중에 전원이 꺼지면 `backup.json` 상태가 `started` 또는 `restore-incomplete`로 남을 수 있습니다. 이 기록은 자동 롤백 대상이 아닙니다. 이때는 다음 순서로 복구하세요.

1. 앱을 닫습니다.
2. 스킬 폴더의 해당 이름 항목을 다른 곳으로 옮깁니다. 정션 내부는 삭제하지 마세요.
3. 백업 폴더의 `previous/` 아래 항목을 스킬 폴더로 옮깁니다.
4. `--status`로 상태를 확인합니다.

## 시험

    py -3 -X utf8 -B -m unittest discover -s tests

`tests/test_update.py`는 임시 폴더에서만 시험합니다. 다음 항목을 확인합니다.

- 상태 판정
- 링크·복사 업데이트와 백업
- resources → assets 전환과 끊어진 정션
- 사용자 수정·추가 파일·외부 폴더 보호
- 이동 실패나 링크 생성 실패 시 앱 전체 복구
- 롤백과 롤백 실패 복구
- 업데이트 후 수정이 있으면 롤백 거부
- v1.1.0 원본 해시 일치(`../../skills-v1.1.0`이 있을 때)
