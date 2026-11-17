#!/usr/bin/env bash
# 현재 체크아웃의 설정을 적용한다. 저장소 갱신은 git으로 따로 한다.
set -euo pipefail

repo="$(cd "$(dirname "$0")" && pwd)"
settings="${CLAUDE_CONFIG_DIR:-$HOME/.claude}/settings.json"

python3 "$repo/claude/install_settings.py" "$settings"
"$repo/link.sh"
