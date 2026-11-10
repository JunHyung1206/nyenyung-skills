#!/usr/bin/env python3
"""SessionStart hook: 현재 프로젝트의 knowledge 기록과 이 세션의 transcript 경로를 컨텍스트에 넣는다.

Claude Code는 hook의 additionalContext가 10,000자를 넘으면 통째로 파일에 저장하고 앞 2,000자만
보여 준다. 그래서 전체를 LIMIT 안에 맞추고, 넘치면 최근 항목부터 항목 단위로 싣고 빠진 항목 수와
파일 경로를 알린다. 교정(pitfalls)을 먼저 싣고 남은 자리에 결정(decisions)을 싣는다.

project-context의 경로 도우미로 기록 위치를 찾는다. Git 저장소가 아니거나 기록이 없어도
세션 시작을 막지 않도록 항상 0으로 끝난다.
"""
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "skills" / "project-context" / "scripts"))
from resolve_project import resolve_project  # noqa: E402

FILES = ("pitfalls.md", "decisions.md")
LIMIT = 9000  # additionalContext 전체 글자 수. Claude Code의 10,000자 상한보다 작게 둔다.
PITFALLS_SHARE = 6000  # 결정이 자리를 다 쓰지 않도록 교정에 먼저 주는 몫
NOTE_ROOM = 200  # 빠진 항목을 알리는 줄의 자리


def entries(text):
    """`- `로 시작하는 줄을 항목으로 나눈다. 이어지는 줄은 앞 항목에 붙고, 첫 항목 앞의 줄(제목)은 버린다."""
    found = []
    for line in text.splitlines():
        if line.startswith("- "):
            found.append(line)
        elif found and line.strip():
            found[-1] += "\n" + line
    return found


def fit(text, room):
    """room 글자 안에 들어가는 본문과 빠진 항목 수. 기록은 뒤에 덧붙이므로 뒤(최근)부터 고른다."""
    if len(text) <= room:
        return text, 0
    items = entries(text)
    if not items:
        return text[:room], 0
    kept = []
    for item in reversed(items):
        if len(item) + 1 > room:
            break
        kept.append(item)
        room -= len(item) + 1
    return "\n".join(reversed(kept)), len(items) - len(kept)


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
    header = "이전 세션에서 사용자가 교정한 것과 내린 결정이다. 계획과 구현에 반영한다."
    room = LIMIT - len(header) - sum(len(line) + 1 for line in lines)
    loaded = False
    for name in FILES if knowledge else ():
        path = knowledge / name
        if not path.is_file():
            continue
        try:
            content = path.read_text(encoding="utf-8").strip()
        except (OSError, UnicodeError):
            continue
        title = "[{}]".format(path)
        share = min(room, PITFALLS_SHARE) if name == "pitfalls.md" else room
        body, omitted = fit(content, share - len(title) - NOTE_ROOM)
        block = ["", title]
        if omitted:
            block.append("최근 항목만 실었다. 앞선 {}개는 이 파일에 있다. 그 영역을 다루기 전에 이 파일에서 찾아 읽는다.".format(omitted))
        block.append(body)
        room -= sum(len(line) + 1 for line in block)
        lines += block
        loaded = True
    if loaded:
        lines.insert(0, header)
    if lines:
        print(json.dumps({"hookSpecificOutput": {"hookEventName": "SessionStart",
                                                 "additionalContext": "\n".join(lines)}}, ensure_ascii=False))


if __name__ == "__main__":
    main()
