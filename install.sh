#!/usr/bin/env bash
# 하네스 저장소를 받거나 갱신하고, link.sh로 링크를 건 뒤 로컬 Claude settings.json에 하네스 값을 합친다.
#   git clone https://github.com/JunHyung1206/agent-harness.git ~/source/agent-harness && ~/source/agent-harness/install.sh
#   ./install.sh   이미 받은 저장소에서 다시 실행
set -euo pipefail

# 내려받다 끊긴 스크립트가 일부만 실행되지 않도록 마지막 줄에서 실행한다.
main() {
  local repo="$HOME/source/agent-harness"
  local settings="${CLAUDE_CONFIG_DIR:-$HOME/.claude}/settings.json"
  local status=0

  # 예전 link.sh가 건 settings.json 링크는 pull로 원본이 지워지기 전에 일반 파일로 바꾼다.
  # 링크를 통해 바뀐 저장소 쪽 내용은 로컬 파일로 옮겼으니 되돌려야 pull이 막히지 않는다.
  if [[ -L "$settings" && "$(readlink "$settings")" == "$repo/"* ]]; then
    if [[ -e "$settings" ]]; then
      cp "$settings" "$settings.tmp"
      mv "$settings.tmp" "$settings"
      git -C "$repo" diff --quiet -- claude/settings.json || git -C "$repo" checkout -- claude/settings.json
    else
      rm "$settings"
    fi
    echo "unlinked: $settings"
  fi

  if [[ -d "$repo/.git" ]]; then
    git -C "$repo" pull --ff-only
  else
    git clone https://github.com/JunHyung1206/agent-harness.git "$repo"
  fi

  "$repo/link.sh" || status=1

  # 다른 곳을 가리키는 링크는 그쪽 관리 방식을 모르므로 덮어쓰지 않는다.
  if [[ -L "$settings" ]]; then
    echo "skipped, settings.json is a link: $settings"
    exit 1
  fi

  mkdir -p "$(dirname "$settings")"
  python3 - "$settings" "$repo/claude/settings.harness.json" <<'PY'
import json, os, sys

path, harness_path = sys.argv[1:]

# 객체는 키마다 합치고, 배열은 기존 항목을 두고 빠진 항목만 더한다. 그 밖에는 하네스 값을 쓴다.
def merge(local, harness):
    if isinstance(local, dict) and isinstance(harness, dict):
        return {**local, **{k: merge(local.get(k), v) for k, v in harness.items()}}
    if isinstance(local, list) and isinstance(harness, list):
        return local + [item for item in harness if item not in local]
    return harness

local = {}
if os.path.exists(path):
    with open(path) as f:
        local = json.load(f)
with open(harness_path) as f:
    merged = merge(local, json.load(f))
if merged != local:
    with open(path + ".tmp", "w") as f:
        json.dump(merged, f, indent=2, ensure_ascii=False)
        f.write("\n")
    os.replace(path + ".tmp", path)
    print(f"merged: {path}")
PY

  exit $status
}

main "$@"
