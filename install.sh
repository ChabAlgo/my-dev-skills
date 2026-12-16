#!/usr/bin/env bash
set -euo pipefail

TARGET="${1:-all}"
WORKSPACE_PATH="${2:-}"
REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

copy_skills_to() {
  local dest="$1"
  mkdir -p "$dest"
  for dir in "$REPO_ROOT"/skills/*/; do
    local name
    name="$(basename "$dir")"
    rm -rf "$dest/$name"
    cp -R "$dir" "$dest/$name"
    if [[ "$name" == "dev-council" ]]; then
      cp "$REPO_ROOT/agents.config.json" "$dest/$name/agents.config.json"
    fi
  done
  echo "[OK] Installed skills to: $dest"
}

case "$TARGET" in
  antigravity) copy_skills_to "$HOME/.gemini/config/skills" ;;
  claude)      copy_skills_to "$HOME/.claude/skills" ;;
  codex)       copy_skills_to "$HOME/.agents/skills" ;;
  all)
    copy_skills_to "$HOME/.gemini/config/skills"
    copy_skills_to "$HOME/.claude/skills"
    copy_skills_to "$HOME/.agents/skills"
    ;;
  workspace)
    if [[ -z "$WORKSPACE_PATH" ]]; then
      echo "Usage: ./install.sh workspace /path/to/project" >&2
      exit 1
    fi
    copy_skills_to "$WORKSPACE_PATH/.agents/skills"
    ;;
  *)
    echo "Unknown target: $TARGET (use: antigravity | claude | codex | all | workspace)" >&2
    exit 1
    ;;
esac
