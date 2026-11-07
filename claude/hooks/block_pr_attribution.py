#!/usr/bin/env python3
"""PreToolUse(Bash) hook: PR 본문에 Claude Code 생성 문구가 들어가는 `gh pr create/edit`를 막는다.

명령 문자열과 `--body-file`/`-F`가 가리키는 파일을 함께 본다. 막을 때는 exit 2와 사유를
stderr로 내보내 Claude가 문구를 빼고 다시 실행하게 한다. 입력을 읽지 못하면 막지 않는다.
"""
import json
import re
import shlex
import sys

PR_COMMAND = re.compile(r"\bgh\s+pr\s+(create|edit)\b")
ATTRIBUTION = re.compile(r"Generated with \[?Claude Code|claude\.com/claude-code", re.IGNORECASE)


def body_files(command):
    try:
        tokens = shlex.split(command)
    except ValueError:
        return []
    paths = []
    for i, token in enumerate(tokens):
        if token in ("--body-file", "-F") and i + 1 < len(tokens):
            paths.append(tokens[i + 1])
        elif token.startswith("--body-file="):
            paths.append(token.split("=", 1)[1])
    return paths


def file_text(path):
    if path == "-":
        return ""
    try:
        with open(path, encoding="utf-8") as f:
            return f.read()
    except (OSError, UnicodeError):
        return ""


def main():
    try:
        event = json.load(sys.stdin)
    except json.JSONDecodeError:
        return 0
    tool_input = event.get("tool_input") if isinstance(event, dict) else None
    command = tool_input.get("command") if isinstance(tool_input, dict) else None
    if not isinstance(command, str) or not PR_COMMAND.search(command):
        return 0
    text = command + "\n" + "\n".join(file_text(p) for p in body_files(command))
    if not ATTRIBUTION.search(text):
        return 0
    print("PR 본문에 'Generated with Claude Code' 문구를 넣지 않는다(사용자 지시). 문구를 빼고 다시 실행한다.",
          file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main())
