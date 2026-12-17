# 변경 이력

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
