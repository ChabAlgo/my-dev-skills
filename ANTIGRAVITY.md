# Antigravity 일반 호출에서 설정 미리보기

## 앱에서 시작하기

1. 개인 설치를 마친 뒤 새 대화에서 `/dev-council`을 입력하고 목록의 스킬을 선택하세요.
2. 예를 들어 “스킬 본문을 읽고 불량 사진 저장 기능을 설계해 줘. 보관 기간과 실패 시 처리는 미정이야. 첫 질문만 해 줘.”라고 요청하세요. 앱이 스킬 본문을 읽어야 할 수 있습니다. 모든 파일 읽기를 금지하면 실행 방식 질문이 누락될 수 있습니다.
3. 설치 시점 참고값과 실행 방식 선택지가 보이면 “저장값 사용. 우선 설정 일치 여부만 확인해 줘.”라고 답하세요. 개인용 스냅샷에서는 지문 확인이 성공해야 적용됩니다. 미확인 상태를 성공으로 간주하지 마세요.

앱과 CLI의 권한 설정은 별개입니다. CLI용 읽기 규칙은 앱에 전달되지 않습니다. 앱의 권한 수준을 높이지 말고 검증이 거부되면 중단하세요. T3에서 저장한 공급자 ID와 위임 옵션은 T3 전용입니다. 앱에서 설정을 확인해도 T3의 위임 도구가 자동 연결되지는 않습니다.


이미 개인 단독판을 설치하고 설정을 저장한 사용자를 위한 선택 기능이다. Windows Antigravity CLI 1.6.4에서 시험했다. [공식 훅 문서](https://antigravity.google/docs/hooks/?tab=cli)의 개인 PreInvocation 이벤트를 사용한다.

my-dev-skills 저장소 루트에서 아래 세 명령 중 필요한 하나를 실행한다. 설치와 제거는 앱 사용을 잠시 멈춘 상태에서 한다. 기존 개인 hooks.json이나 같은 이름의 파일이 있으면 설치하지 않는다.

```powershell
py -3 -I -S -B -X utf8 tools/agy_hook.py install
py -3 -I -S -B -X utf8 tools/agy_hook.py verify
py -3 -I -S -B -X utf8 tools/agy_hook.py remove
```

평소처럼 `/dev-council 주문을 가져오는 기능을 설계해줘. 중복 처리는 미정이야.`라고 입력한다. 별도 실행기와 경로 입력은 필요 없다.

- 개인 훅은 다른 프로젝트를 포함한 모든 모델 호출에서 로컬 Python을 시작한다. 훅은 입력 JSON을 받아 기록하지 않는다. 첫 호출에서 소문자 명령으로 시작하고 설계·구현·개발·만들·기획·미정 또는 design, implement, build를 포함할 때만 설정을 확인한다. 단서가 없으면 기존 스킬을 따른다. 단서가 있는 단순 질문도 설정 조회가 일어날 수 있다.
- 현재 사용자 홈 아래의 MY_DEV_SKILLS_HOME 또는 기본 .my-dev-skills 폴더를 검사한다. 파일 링크 및 하드 링크, 지원하지 않는 경로, 접근 오류가 있으면 중단한다. 경로 구성요소는 문자·숫자·밑줄·점·공백·하이픈만 지원하며 끝 공백과 끝 점은 제외한다. 괄호가 있는 Python 설치 경로도 지원하지 않는다.
- 미리보기로 모드, 공급자·모델·강도, 검토 수준, 병렬 여부, 경로 지문을 현재 모델에 전달한다. 이 정보는 대화 기록에 남을 수 있다. 모델 이름에 민감 정보를 넣지 않는다. 기록된 값은 재사용하지 않는다. 실제 적용 전 settings.py show로 활성 설정과 내용을 다시 확인한다. 경로 지문은 절대 경로 문자열 UTF-8의 SHA-256이다. 기본 파일 미생성 시 기존 스킬에 맡긴다.
- 훅은 설정·권한을 수정하지 않는다. 시간 초과(3초), 실행 실패나 설치 지문 불일치 시 기존 절차를 따른다. 앱·Python·스킬·저장소 갱신 전 설치 당시의 Python과 원본 스크립트로 제거한다.
- 수동 복구 시 ~/.gemini/config를 먼저 백업한다. hooks.json의 dev-council-preview 항목이 이 설치의 명령과 일치하는지 확인한 후 그 항목만 제거한다. 해당 항목이 유일하면 파일을 별도로 보관해 비활성화할 수 있다. 연결이 끊긴 뒤 dev-council-preview.py와 dev-council-preview.sha256을 확인해 별도 보관한다. 다른 설정은 보존한다.


## Windows에서 훅 실행이 거부될 때

Windows에서 Antigravity는 훅을 cmd.exe로 시작한다. 이 단계에서 접근이 거부되면 Python 코드는 실행되지 않는다. Windows 권한이나 보안 설정은 유지한다. 개인 단독판을 아래 방식으로 갱신하면 시작 질문에서 셸이나 파일로 설정을 다시 읽으려는 시도를 줄일 수 있다. 일반판과 기존 --bind-preview 방식은 그대로다.

이미 설정한 개인 설치 전용이다. PIN은 직전 설치 시 별도로 보관한 manifest.json SHA-256으로 바꾼다. 현재 훅이 있다면 설치 당시의 스크립트 및 Python으로 verify와 remove를 먼저 실행한다. 다른 훅을 덮어쓰지 않는다.

```powershell
py -3 -X utf8 -B tools/refresh_single.py portable --expect PIN --hook-preview
py -3 -X utf8 -B tools/refresh_single.py portable --expect PIN --hook-preview --apply
py -3 -I -S -B -X utf8 tools/agy_hook.py install
py -3 -I -S -B -X utf8 tools/agy_hook.py verify
```

각 단계가 실패하면 멈춘다. 새 PIN과 출력된 run 폴더의 previous 백업을 보관한다. 복구는 기존 훅을 제거한 뒤 이전 설치 폴더의 지문을 확인하고 현재 설치를 별도 보관한 다음 previous 사본을 원래 위치로 복원한다. 원래 훅이 있었다면 복원한 버전에서 다시 설치한다.

이 방식을 유지하려면 갱신할 때마다 `--hook-preview`를 지정한다. 옵션을 빼면 기본 동작으로 돌아간다. 이 모드는 현재 턴의 훅 미리보기가 없으면 저장값 선택을 생략한다. 설정이 아예 없는 첫 사용자도 이 모드에서는 최초 설정이 자동으로 시작되지 않으므로 초기 설정은 일반판에서 마친다. 모델 지침이므로 도구 미호출을 기술적으로 강제하지 않는다. 후속 적용 전에는 실제 설정 경로의 UTF-8 SHA-256 및 settings.py show 결과를 대조한다.

## Windows에서 첫 질문에 명령 실행이 거부될 때

개인 PC에서만 사용하는 단독판은 설치 당시 모델 이름·공급자·강도·모드·검토 수준·병렬 여부를 SKILL.md에 넣어 첫 질문을 표시할 수 있다. 이 사본과 백업은 공유하지 않는다. 호출한 모델에 표시 정보가 전달된다. 기본 빌드에는 포함되지 않는다.

1. 개인 설정과 기존 설치를 백업한다. 기존 전용 훅을 사용했다면 먼저 `py -3 -I -S -B -X utf8 tools/agy_hook.py verify` 성공 후 같은 명령의 verify를 remove로 바꾼다. 다른 훅이 있거나 검증이 실패하면 중단한다.
2. `py -3 -X utf8 -B tools/refresh_single.py portable --snapshot-preview --expect <현재 설치 manifest.json의 신뢰한 SHA256>`으로 후보를 확인한 뒤 같은 명령에 `--apply`를 붙인다. 출력의 새 지문과 백업 경로를 보관한다.
3. 새 대화에서 /dev-council로 설계를 요청한다. 첫 화면은 활성 설정을 확인하지 않는다. 저장값 사용 직전 설치본에 표시된 settings.py show --expect-preview 명령으로 경로와 내용을 검사한다. 검증 실패 시 적용하지 않는다. 설정 변경 뒤에는 새 지문으로 2번을 반복한다. 실시간 조회가 필요하면 기존 --hook-preview 방식으로 복구 후 훅을 다시 설치한다.

갱신할 때도 --snapshot-preview를 지정한다. 생략하면 일반판으로 돌아간다. 샌드박스가 검증을 막으면 자동 재시도나 권한 상승 없이 저장값 적용을 중단한다.

### Windows CLI에서 저장값 검증이 거부되는 경우

개인용 Windows 단독판을 --snapshot-preview로 갱신하면 해당 Python 실행 파일의 실제 경로를 PowerShell 명령에 사용한다. 신뢰한 Python으로 갱신하고 이전·삭제하면 새 위치에서 다시 갱신한다. 개인 설치본에는 이 경로가 포함된다.

검증에 필요한 추가 권한은 활성 preferences.json 한 파일의 읽기다. 모델 설정만 있는 일반 파일인지 확인한다. [공식 샌드박스 문서](https://antigravity.google/docs/sandbox/)의 read_file 규칙을 사용한다. 먼저 CLI 한 세션에만 --settings로 시험한다. 예시의 사용자 이름은 실제 경로로 바꾼다.

```json
{"permissions":{"allow":["read_file(C:\\Users\\NAME\\.my-dev-skills\\preferences.json)"]}}
```

일반 CLI 호출에 계속 적용하려면 ~/.gemini/antigravity-cli/settings.json을 백업하고 기존 설정을 유지하며 permissions.allow에 위 항목 하나만 더한다. 이 권한은 해당 CLI의 다른 세션에도 적용된다. 앱 설정은 별개다. 상위 폴더·와일드카드·쓰기 허용을 추가하거나 기존 거부 규칙을 없애지 않는다. 설정 위치 변경·제거 시 추가한 항목을 삭제한다. 한 번만 검증하고 불일치나 거부 시 중단한다. 이 권한은 저장값 확인 전용이며 검토 기록 작성이나 다른 공급자 실행을 허용하지 않는다.

WindowsApps 별칭, 네트워크 경로와 따옴표 등 지원하지 않는 문자가 포함된 Python 경로는 거부한다. 로컬 정식 python.exe 경로를 사용한다. 공백과 괄호는 지원한다.
