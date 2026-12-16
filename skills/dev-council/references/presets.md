# 선택 가능한 3-에이전트 프리셋 안내

`agents.config.json`에 정의된 프리셋 또는 개별 에이전트 3종을 자유롭게 조합할 수 있습니다.

## 기본 프리셋
1. **`hybrid-trinity` (기본값 · 추천)**
   - 구성: `claude_architect`, `codex_verifier`, `gemini_synthesizer`
   - 동작: PC에 설치된 외부 CLI(`claude`, `codex`, `gemini`)를 병렬 실행하고, 미설치 CLI는 대응하는 내부 독립 서브에이전트(`role_architect`, `role_qa_tester`, `role_regression_guard`)로 자동 폴백합니다.
2. **`subagent-roles` (외부 CLI 불필요)**
   - 구성: `role_architect`, `role_qa_tester`, `role_regression_guard`
   - 동작: 현재 사용 중인 AI 툴 내부에서 서로 다른 3개 관점의 독립 서브에이전트로만 협의합니다.
3. **`cli-strict` (외부 CLI 3종 강제)**
   - 구성: `claude_architect`, `codex_verifier`, `gemini_synthesizer` (`allow_subagent_fallback: false`)
   - 동작: 3개 외부 CLI가 모두 설치·인증된 환경에서 엄격한 이기종 모델 교차 검증을 수행합니다.

## 실행 시 원하는 3개 직접 조합 예시
```bash
# Claude CLI + Codex CLI + 내부 회귀 수호자 조합
python scripts/council.py run --stage build-verify --packet diff.md --agents claude_architect,codex_verifier,role_regression_guard
```

새 CLI(예: 로컬 LLM, Aider, 특정 모델 플래그)를 추가하고 싶다면 저장소 루트의 `agents.config.json`의 `agents` 객체에 항목을 추가하기만 하면 됩니다.
