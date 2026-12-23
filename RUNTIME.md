# dev-council 실행과 복구

저장소 루트에서 Python 3.11 이상으로 실행한다. 예시는 PowerShell 기준이며 다른 환경에서는 `py -3`을 `python3`로 바꾼다. 실행 기록은 기본적으로 사용자 홈 아래 `.my-dev-skills`에 저장된다. `MY_DEV_SKILLS_HOME`은 절대 경로로 지정한다.

## 변경 위험도

```powershell
$c = 'skills/dev-council/scripts/council.py'
py -3 -X utf8 -B $c triage --diff change.diff
py -3 -X utf8 -B $c prepare --stage build-verify --packet review.txt --diff change.diff
```

UTF-8 통합 diff의 SHA-256, 파일 수, 변경 행 수, 사유와 권장 수준을 JSON으로 출력한다. 작은 문서 변경(50행 이하)은 light, 일반 변경은 standard다. 보안·데이터·설치·배포·실행·API·바이너리·삭제·이름 변경 신호, 300행 이상, 10파일 이상 또는 경로·변경 행을 식별하지 못한 입력은 strict로 올린다. 빈 입력은 거절한다. 키워드 규칙은 오탐과 누락이 가능하다. 전체 변경을 담은 diff를 제공하고 직접 확인한다.

`prepare`, `run`, `t3-prepare`에 `--diff`를 추가하면 자동 판정, 명시한 수준, 고정 설정 중 가장 높은 수준을 적용한다. 생략하면 기존 단계별 정책을 유지한다. 계획에 지문과 판정 근거를 보존하고 이후 검토에서 원본 diff 변경을 거절한다. 검토자에게 전달되는 자료는 계속 `--packet`이다. 필요한 변경 내용을 승인된 패킷에 포함한다.

## 로컬 검증

```powershell
py -3 -X utf8 -B $c verify-run --cwd . --timeout 120 -- py -3 -X utf8 -B -m unittest discover -s tests
```

구분자 `--` 뒤에 직접 선택한 실행 파일과 인수를 개별 전달한다. 패킷이나 모델이 제안한 문자열을 자동 실행하지 않는다. 표준 입력은 닫고 `shell=False`로 실행한다. 샌드박스는 제공하지 않는다. 신뢰할 수 있는 프로그램만 사용하고 비밀이나 민감 자료를 인수에 넣지 않는다. 시간 제한은 직접 실행한 프로세스에 적용된다.

`--out` 또는 기본 `verification` 아래 고유 폴더에 시작 정보, 표준 출력·오류 원본, 명령·경로·UTC 시각·경과 초·실제 종료 코드·변경 지문을 담은 verification.json 및 SHA-256을 남긴다. 출력과 인수가 그대로 저장되므로 저장소 밖의 보호된 위치를 사용한다. 사용량은 관측할 수 없어 `usage=null`, `usage_status=unknown`이다. 실행기 종료 코드는 성공 0, 명령 실패 1, 시간 초과·시작 오류 2, 중단 130이다. 검증 성공은 해당 명령의 종료 코드만 나타낸다.

기본 지문은 Git HEAD와 작업 트리·스테이징 diff, 무시되지 않은 미추적 파일 내용을 포함한다. 해당 실행의 증거 폴더는 미추적 파일 집계에서 제외한다. 무시 파일과 하위 저장소 내부 전체는 보장하지 않는다. Git 사용 불가·초기 커밋 없음 등은 `changed=null`이다. `--diff 경로`를 지정하면 그 파일만 전후 비교한다. 고정된 diff 파일로 작업 트리 불변성을 판단할 수 없다.

## 상태와 중단 후 처리

```powershell
py -3 -X utf8 -B $c status --run-dir $run
py -3 -X utf8 -B $c resume --run-dir $run
```

두 명령 모두 읽기 전용이다. 출력의 state와 next를 확인한다. 조회 성공 코드 0만으로 검토를 승인하지 않는다.

- PREPARED는 같은 입력으로 run을 시작한다. CLI 1차 중단은 새 실행으로 시작한다.
- PENDING은 기존 T3 계획과 아직 기록되지 않은 missing_seats만 사용한다. 같은 호스트에서 원래 위임 결과를 t3-record 또는 t3-recheck-record로 기록한다. 이미 봉인된 좌석을 재선택하지 않는다.
- RECHECK_REQUIRED는 기존 실행과 취합본을 지정해 recheck 또는 t3-recheck-prepare를 실행한다. CLI 재검토 중단 시 기존 시도 기록을 보존한다.
- BLOCKED는 문제를 수정한 뒤 새 검토를 시작한다. PASS는 검토 판정이다. VERIFICATION_ 접두 상태는 별도 명령 결과다.
- INCOMPLETE는 실행 중인지 먼저 확인한다. 중단된 기록은 보존하고 새 실행을 시작한다. 봉인 불일치나 원본 변경 시 오류로 종료한다.

T3 세션 예약, 좌석 기록, 감사 JSONL 동기화와 결과 봉인은 같은 사용자 홈의 잠금 안에서 처리한다. 모든 호스트가 같은 홈과 버전을 사용해야 한다. .gate 파일은 OS 잠금용으로 계속 유지한다. 기록 실패 시 .audit-pending 표지가 남을 수 있으며 이후 같은 실행의 좌석 추가를 차단한다. 잠금 대기 실패는 실행 기록에 포함되지 않는다. 봉인된 결과의 실패 횟수는 확정 시점 기준이다. 이후 거절된 제출은 감사 원장에만 남는다. 해시 검사는 우발적 변경 확인용이며 쓰기 권한이 있는 사용자의 위조를 막는 서명은 아니다.

## 통합 실행

`inspect --cwd PROJECT`는 로컬 파일 이름에서 프로젝트 특징을 찾는다.
[작업표와 증거](skills/dev-council/references/intent.md) 및 [상황별 처리와 예산](skills/dev-council/references/workflow.md)을 참조한다.
구현 단계에 diff가 없으면 strict를 기본 적용한다. 사용자 승인에 따른 예외는 --confirmed-lower와 --level을 함께 쓴다.
status는 기록된 결과를 조회하고 resume는 검증 기록의 현재 재사용 가능 여부도 확인한다. 두 명령 모두 작업을 재실행하지 않는다.
