# 사용자 설정

settings.py setup --stdin 입력 예시. model은 실제 선택한 ID로 교체한다.

    {"mode":"single","members":[{"provider":"codex","model":"MODEL_ID","effort":"high"}],"level":"auto","parallel":true}

multi는 메인·서브 1·서브 2 순으로 서로 다른 기반 모델을 지정한다. 공급자 접두사, 날짜, 강도, [1m] 등만 다른 모델은 중복이다. 기존 v1.0.0 설정은 경고와 함께 읽는다. CLI는 codex, claude, antigravity를 지원한다. default는 CLI 강도 생략이다. ~/.my-dev-skills/providers.json에는 CLI별 절대 경로를 지정할 수 있다.

T3는 활성 공급자의 식별자를 사용한다. `settings.py setup --catalog-mode t3 --stdin`에 위 형식을 전달하고 `settings.py save-t3-targets --stdin`에 같은 순서로 아래 문서를 전달한다. INSTANCE와 MODEL_ID는 실제 선택값으로 바꾼다.

    {"members":[{"providerInstanceId":"INSTANCE","model":"MODEL_ID","options":{"reasoningEffort":"high","fastMode":false}}]}

`~/.my-dev-skills/t3-targets.json`에 version 1과 preferences.json 원본의 preferences_sha256이 자동으로 기록된다. `show-t3-targets`로 확인한다. 변경 시 두 저장 명령에 --replace를 명시한다. 해시가 어긋나면 대상 선택을 다시 확인한다.

options에는 지원되는 강도 문자열(reasoningEffort, effort, thought_level, reasoning_effort), false인 fastMode·ultracode, serviceTier(default 또는 priority)만 허용된다. 그중에서도 orchestrator_capabilities가 그 모델에 표시한 옵션만 넣는다. 미지원 옵션은 위임이 거부되며 봉인된 실행 계획은 고칠 수 없으므로 새로 준비한다. 권한과 격리 옵션은 저장하지 않는다. 일회성은 첫 JSON에 두 번째 문서의 members 배열을 targets 키로 추가해 t3-prepare --targets-stdin으로 전달한다. 개인 설정은 바뀌지 않으며 검토 기록은 남는다.
