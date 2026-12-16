# my-dev-skills — 3-Stage Modular Dev Skills + Selectable 3-Agent Council

오픈소스 AI 개발 스킬들(`grill-me` 역프롬프트 · `OpenSpec` Delta 변경 명세 · `superpowers` 단계별 검증)의 핵심 장점만 통합하고, **선택 가능한 3-에이전트 독립 협의(Hybrid Council)**를 결합한 개인/팀용 GitHub 스킬 저장소입니다.

**Antigravity · Claude Code · Codex** 3종 모두에서 동일하게 설치해 사용할 수 있습니다.

---

## 1. 포함된 4개 모듈형 스킬

| 스킬 | 단계 | 핵심 역할 |
| :--- | :--- | :--- |
| **`dev-council`** | 통합 진입점 | 작업 크기 판단 후 1→2→3단계 라우팅 + 선택형 3-에이전트 독립 협의 실행 (`council.py`) |
| **`reverse-spec`** | 1단계: 역프롬프트 & 명세 | 질문으로 요구사항·Non-Goals·예외·데이터 계약 도출 → `docs/SPEC.md` 또는 `docs/CHANGES/` 확정 |
| **`build-verify`** | 2단계: 구현 & 검증 | 작은 단위 구현 + 실제 빌드·테스트 실행 + 3-에이전트 독립 버그·누락 감사 |
| **`evolve-maintain`** | 3단계: 추가·변경·이식 | 변경 전 기준선 고정 + 영향도·이식성 분석 + 기존 기능 회귀 방지 + ADR(`DECISIONS.md`) · Git 커밋 |

---

## 2. 선택 가능한 3-에이전트 협의 (Hybrid Council)

한 에이전트가 혼자 결론내리지 않도록 **사용자가 고른 3개 에이전트**에게 동일한 SHA-256 패킷을 독립 전달하고, 결과를 **① 공통 합의(3/3) ② 이견 비교(사용자 선택) ③ 단독 경고(버그·회귀 리스크)**로 종합해 보고합니다.

- **하이브리드 동작 (`hybrid-trinity`, 기본값):** PC에 설치된 외부 AI CLI(`claude`, `codex`, `gemini`)를 병렬 호출하고, 미설치 CLI는 내부 독립 역할 서브에이전트로 자동 폴백합니다.
- **내부 전용 (`subagent-roles`):** 외부 CLI 없이 3개 독립 역할(아키텍트 · QA 감사관 · 회귀 수호자)로만 협의합니다.
- **직접 3종 선택:** `--agents claude_architect,codex_verifier,role_regression_guard`처럼 원하는 3개 조합을 자유롭게 선택하거나 `agents.config.json`에 새 CLI를 추가할 수 있습니다.

---

## 3. 설치 및 사용법

### Windows (PowerShell)
```powershell
# Antigravity + Claude Code + Codex 3종 전역 일괄 설치
.\install.ps1 -Target all

# 특정 툴만 설치 (antigravity | claude | codex)
.\install.ps1 -Target antigravity

# 특정 프로젝트(.agents/skills/)에만 설치
.\install.ps1 -Target workspace -WorkspacePath "C:\path\to\your-project"
```

### macOS / Linux
```bash
./install.sh all
```

### CLI 감지 & 자체 테스트
```powershell
python skills/dev-council/scripts/council.py detect
python skills/dev-council/scripts/council.py list-presets
python skills/dev-council/scripts/council.py self-test
```

---

## 4. 내 GitHub에 올려서 관리하기
```powershell
git remote add origin https://github.com/<내계정>/my-dev-skills.git
git push -u origin master
```
이후 다른 PC에서 `git clone` → `.\install.ps1 -Target all`만 실행하면 나만의 3단계 멀티-에이전트 개발 환경이 즉시 복원됩니다.
