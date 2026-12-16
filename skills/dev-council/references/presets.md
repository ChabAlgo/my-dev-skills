# 사용자 설정

settings.py setup --stdin 입력 예시. model은 실제 선택한 ID로 교체한다.

    {"mode":"single","members":[{"provider":"codex","model":"MODEL_ID","effort":"high"}],"level":"auto","parallel":true}

multi에서는 members에 서로 다른 공급자/모델 조합 세 개를 메인 먼저 기록한다. 공급자 이름은 codex, claude, antigravity 중 하나다. 강도는 공급자가 지원하는 표기만 사용한다. default는 강도 생략이다. CLI 경로는 사용자 홈의 .my-dev-skills/providers.json에 공급자별 절대 경로 문자열로 저장할 수 있다. 실행 기록은 개인 설정 폴더의 runs에 둔다.
