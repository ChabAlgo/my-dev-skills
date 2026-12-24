# Orca에서 dev-council 사용하기

최초 실행에 고유 `--request-id`를 쓰고 호스트 위임 직전 좌석별 `claim` 성공을 확인한다. [중복 발송 방지](council-protocol.md#중복-발송-방지)를 따른다.

Orca에서 사용하는 Codex 또는 Claude Code에 기존 방식으로 스킬을 설치한다. 조율 세션에서
`$dev-council Orca로 현재 변경을 검토해줘`라고 요청한다. 아래 명령은 조율 에이전트가 실행한다.
Windows 예시는 스킬의 scripts 폴더 기준이며, 실제 작업 디렉터리에서는 스크립트와 입력의 절대 경로를 쓴다.

## 준비

- 실제 Orca 조율 세션에서만 선택한다. PATH에 orca가 있어도 T3나 단독 CLI 경로를 바꾸지 않는다.
  `orca skills get orchestration --full`로 [현재 명령](https://orca.dev/docs/cli/orchestration)을 확인한다.
  워커와 조율자가 같은 파일 경로를 읽을 수 있어야 한다. 원격·WSL 경로가 다르면 중단한다.
- `settings.py show`와 최초 설정 4단계를 따른다. provider는 워커 서버의 에이전트 ID다.
  모델과 강도 및 조율자와 메인의 일치를 확인한다. 지원하지 않는 값은 교체하거나 생략하지 않는다.
  default는 강도를 지정하지 않는다. 일회성은 `orca-prepare --config-stdin`에 [설정 JSON](presets.md)의
  mode, members, level, parallel만 전달한다. 저장 요청 시 `settings.py setup --catalog-mode orca --stdin`을 쓴다.
  설정 파일은 다른 호스트와 공용이다. T3 전용 대상 파일과 옵션은 Orca에 적용되지 않는다.
- 승인된 검토 자료에서 비밀값을 제외하고 작업 트리 스냅샷을 남긴다. 조율자는 검토 좌석에서 제외한다.

## 위임

```powershell
orca orchestration run-create --objective "dev-council review"
py -3 -X utf8 -B council.py orca-prepare --stage build-verify --packet review.txt --level strict
```

기존 전용 Run이 있으면 재사용한다. 준비 명령은 JSON을 출력하며 워커 실행은 조율자가 맡는다.
각 seats 항목의 orca.create 배열을 인자 단위로 실행한다. 반환된 작업 ID로 orca.start의
`<taskId>` 한 항목만 교체해 실행한다. 예를 들어 Python에서는 `subprocess.run(argv, check=True, shell=False)`를 쓴다.
문자열로 이어 붙이지 않는다. 현재 작업 트리에서 매번 새 워커를 시작하며 기존 터미널을 재사용하지 않는다.
좌석별 task ID, dispatch ID, 실제 워커 세션 ID를 보관한다. 0번부터 시작하고 parallel이 거짓이면 순차 실행한다.
워커는 지정된 검토 파일만 읽고 주입받은 ID로 아래와 같이 결과를 전송한다.

```text
orca orchestration send --type worker_done --subject review --body <검토원문> --task-id <taskId> --dispatch-id <dispatchId> --outcome succeeded
```

조율자는 위임 후 턴을 끝내고 알림을 기다린다. 알림이 지시하면 `orca orchestration check --run <runId>`를 실행한다.
응답의 작업·배정·세션 ID를 위임 기록과 대조한다. 확인 불가하면 통과 처리하지 않는다.

## 기록과 재개

`py -3 -X utf8 -B council.py orca-record --run-dir DIR --seat 0 --stdin`에 다음 형식의 JSON을 한 좌석씩 전달한다.
host_thread_id는 조율 세션, child_thread_id는 실제 워커 세션이다. 두 지문은 각각 작업 전후 직접 계산한다.
요청 모델과 옵션은 실제 실행 인자를 쓰고 관측하지 못한 값만 null로 둔다. text는 메시지 본문 전체다.

```json
{"host_thread_id":"host","child_thread_id":"worker","task_id":"task_1","dispatch_id":"dispatch_1","agent":"codex","outcome":"succeeded","status":"completed","isolation":"shared","git_before":"S","git_after":"S","requested_model":"gpt-6.3-astra","requested_options":{"effort":"medium"},"observed_model":null,"observed_options":null,"text":"근거\nNONCE: N\nSHA256: D\nVERDICT: PASS"}
```

검토를 완수하면 BLOCK이어도 succeeded다. 실행 실패는 failed, 취소는 cancelled로 status에 기록한다.
같은 좌석을 재시도하지 않는다. 0은 해당 기록 성공이며 전체 판정은 `status --run-dir DIR`로 확인한다.
1은 반려, 2는 오류다. 3이면 같은 Run에서 `orca-recheck-prepare --run-dir DIR --summary FILE`을 수행하고
새 워커 두 명의 결과를 `orca-recheck-record`로 기록한다. 중단 시 `resume --run-dir DIR`의 next를 따른다.
증거는 조율자가 제출한 host-attested 등급이다. [공통 검토 원칙](council-protocol.md)을 적용한다.
