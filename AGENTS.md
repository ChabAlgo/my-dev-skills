# My Dev Skills

공개용 스킬은 skills/<name>/SKILL.md 구조를 유지한다. Python 3.11 이상 표준 라이브러리만 사용한다. 실행자 설정과 검토 기록은 저장소 밖에 둔다. 하위 작업은 재위임하지 않는다. 설치는 기존 대상을 교체하지 않는다.

Windows 검증은 py -3 -X utf8 -B -m unittest discover -s tests, 다른 환경은 python3 -X utf8 -B -m unittest discover -s tests 로 실행한다. 실제 공급자 호출은 승인된 검토 자료만 사용한다.
