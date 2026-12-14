#!/usr/bin/env bash
# 이 저장소를 원본으로 Codex·Claude·Gemini 개인 하네스 경로에 심볼릭 링크를 건다.
#   ./link.sh          링크 생성·갱신
#   ./link.sh --check  바꾸지 않고 상태만 확인
set -euo pipefail

REPO="$(cd "$(dirname "$0")" && pwd)"
CODEX="${CODEX_HOME:-$HOME/.codex}"
CLAUDE="${CLAUDE_CONFIG_DIR:-$HOME/.claude}"
GEMINI="$HOME/.gemini"
BACKUP="$HOME/.agent-harness-backup/$(date +%Y%m%d-%H%M%S)"
CHECK=false
[[ "${1:-}" == "--check" ]] && CHECK=true
status=0

# Codex는 링크된 rules 파일을 조용히 무시하므로 rules는 폴더째 링크한다.
pairs=(
  "$REPO/AGENTS.md|$CODEX/AGENTS.md"
  "$REPO/codex/rules|$CODEX/rules"
  "$REPO/claude/CLAUDE.md|$CLAUDE/CLAUDE.md"
  "$REPO/gemini/GEMINI.md|$GEMINI/GEMINI.md"
)
# Gemini는 오케스트레이션과 글 검수만 직접 하므로 공용 스킬 가운데 아래만 건다. 나머지는 워커인 Claude가 쓴다.
GEMINI_SKILLS=" fresh-read-review obsidian-recall obsidian-save project-context study-coach task-framing writing-tone "
# Gemini CLI는 ~/.gemini/skills, Antigravity는 ~/.gemini/config/skills에서 전역 스킬을 읽는다.
GEMINI_SKILL_DIRS=("$GEMINI/skills" "$GEMINI/config/skills")
for dir in "$REPO"/skills/*/; do
  name="$(basename "$dir")"
  pairs+=("$REPO/skills/$name|$CODEX/skills/$name" "$REPO/skills/$name|$CLAUDE/skills/$name")
  [[ "$GEMINI_SKILLS" == *" $name "* ]] || continue
  for skills in "${GEMINI_SKILL_DIRS[@]}"; do
    pairs+=("$REPO/skills/$name|$skills/$name")
  done
done
# 서브에이전트는 Claude만 쓴다. 도구가 설치한 다른 에이전트와 같은 폴더에 있으므로 파일 단위로 링크한다.
for file in "$REPO"/claude/agents/*.md; do
  pairs+=("$file|$CLAUDE/agents/$(basename "$file")")
done
# Claude 워커를 지휘하는 스킬은 Gemini만 쓴다. skills/에 두면 워커인 Claude도 읽으므로 따로 둔다.
for dir in "$REPO"/gemini/skills/*/; do
  name="$(basename "$dir")"
  pairs+=("$REPO/gemini/skills/$name|$GEMINI/skills/$name" "$REPO/gemini/skills/$name|$GEMINI/config/skills/$name")
done

link() {
  local src="$1" dest="$2"
  [[ -L "$dest" && "$(readlink "$dest")" == "$src" ]] && return
  if $CHECK; then
    echo "not linked: $dest"
    status=1
    return
  fi
  if [[ -L "$dest" ]]; then
    ln -sfn "$src" "$dest"
  elif [[ -e "$dest" ]]; then
    # 저장소와 내용이 같을 때만 백업으로 옮기고 링크로 바꾼다.
    if ! diff -rq "$src" "$dest" >/dev/null; then
      echo "skipped, differs from repo: $dest"
      status=1
      return
    fi
    mkdir -p "$BACKUP$(dirname "$dest")"
    mv "$dest" "$BACKUP$dest"
    ln -s "$src" "$dest"
  else
    mkdir -p "$(dirname "$dest")"
    ln -s "$src" "$dest"
  fi
  echo "linked: $dest"
}

for pair in "${pairs[@]}"; do
  link "${pair%%|*}" "${pair#*|}"
done

# 저장소에서 지운 스킬·에이전트를 가리키는 링크를 정리한다.
for entry in "$CODEX"/skills/* "$CLAUDE"/skills/* "$CLAUDE"/agents/* "$GEMINI"/skills/* "$GEMINI"/config/skills/*; do
  [[ -L "$entry" && "$(readlink "$entry")" == "$REPO/"* && ! -e "$entry" ]] || continue
  if $CHECK; then
    echo "dangling: $entry"
    status=1
  else
    rm "$entry"
    echo "removed dangling: $entry"
  fi
done

# Gemini 목록에서 뺀 공용 스킬의 링크를 정리한다. 대상 폴더가 남아 있어 위의 정리로는 지워지지 않는다.
for skills in "${GEMINI_SKILL_DIRS[@]}"; do
  for entry in "$skills"/*; do
    [[ -L "$entry" && "$(readlink "$entry")" == "$REPO/skills/"* ]] || continue
    [[ "$GEMINI_SKILLS" == *" $(basename "$entry") "* ]] && continue
    if $CHECK; then
      echo "not for gemini: $entry"
      status=1
    else
      rm "$entry"
      echo "removed, not for gemini: $entry"
    fi
  done
done

# git 훅은 전역 core.hooksPath로 모든 저장소에 건다. 다른 경로가 이미 설정돼 있으면 덮어쓰지 않는다.
hooks_path="$(git config --global --get core.hooksPath || true)"
if [[ "$hooks_path" != "$REPO/git-hooks" ]]; then
  if $CHECK; then
    echo "git core.hooksPath not set to: $REPO/git-hooks"
    status=1
  elif [[ -n "$hooks_path" ]]; then
    echo "skipped, core.hooksPath already set: $hooks_path"
    status=1
  else
    git config --global core.hooksPath "$REPO/git-hooks"
    echo "set git core.hooksPath: $REPO/git-hooks"
  fi
fi

exit $status
