#!/usr/bin/env python3
"""SessionStart hook: 현재 프로젝트의 knowledge 기록과 이 세션의 transcript 경로를 컨텍스트에 넣는다.

project-context의 경로 도우미로 기록 위치를 찾는다. Git 저장소가 아니거나 기록이 없어도
세션 시작을 막지 않도록 항상 0으로 끝난다.
"""
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "skills" / "project-context" / "scripts"))
from resolve_project import resolve_project  # noqa: E402

FILES = ("pitfalls.md", "decisions.md")
MAX_CHARS = 6000


def main():
    try:
        event = json.load(sys.stdin)
    except json.JSONDecodeError:
        return
    if not isinstance(event, dict):
        return
    lines = []
    transcript = event.get("transcript_path")
    if transcript:
        lines.append("이 세션의 transcript: {}".format(transcript))
    try:
        knowledge = Path(resolve_project(event.get("cwd") or ".")["memory_dir"]) / "knowledge"
    except (ValueError, OSError):
        knowledge = None
    if knowledge:
        for name in FILES:
            path = knowledge / name
            if path.is_file():
                try:
                    content = path.read_text(encoding="utf-8").strip()[:MAX_CHARS]
                except (OSError, UnicodeError):
                    continue
                lines += ["", "[{}]".format(path), content]
    if len(lines) > 1:
        lines.insert(0, "이전 세션에서 사용자가 교정한 것과 내린 결정이다. 계획과 구현에 반영한다.")
    if lines:
        print(json.dumps({"hookSpecificOutput": {"hookEventName": "SessionStart",
                                                 "additionalContext": "\n".join(lines)}}, ensure_ascii=False))


if __name__ == "__main__":
    main()
