# AGENTS.md — my-dev-skills

이 저장소는 **Antigravity · Claude Code · Codex**에서 공통으로 사용하는 모듈형 개발 스킬 패키지입니다.

## 핵심 규칙
1. 모든 스킬은 `skills/<skill-name>/SKILL.md` 구조를 따르며 YAML frontmatter(`name`, `description`)를 필수 포함합니다.
2. `SKILL.md`는 간결하게 유지하고, 상세 절차와 양식은 `references/`·`resources/`·`scripts/`로 분리(Progressive Disclosure)합니다.
3. `skills/dev-council/scripts/council.py`는 외부 패키지 의존성 없이 **Python 표준 라이브러리만** 사용해 어느 환경에서도 바로 실행 가능해야 합니다.
4. 재귀 위임 방지: 환경 변수 `DEV_COUNCIL_WORKER=1`이 설정된 하위 세션에서는 절대 상위 협의 스킬을 재호출하지 않습니다.

## 검증 명령어
```powershell
python skills/dev-council/scripts/council.py detect
python skills/dev-council/scripts/council.py list-presets
python skills/dev-council/scripts/council.py self-test
```
