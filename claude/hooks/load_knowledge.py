#!/usr/bin/env python3
"""SessionStart hook: 현재 프로젝트의 knowledge 기록과 이 세션의 transcript 경로를 컨텍스트에 넣는다.

기록 전문은 세션마다 수천 자를 차지하므로 항목마다 한 줄 요약(교정은 상황과 할 일, 결정은 앞부분)만
싣고, 전문은 파일에서 찾아 읽게 한다. 전체를 LIMIT 안에 맞추고, 넘치면 최근 항목부터 싣고 빠진
항목 수와 파일 경로를 알린다. 교정(pitfalls)을 먼저 싣고 남은 자리에 결정(decisions)을 싣는다.

압축 뒤에 다시 실행될 때는 select_knowledge.py가 적어 둔 '이미 넣은 항목' 목록을 지워, 사라진 전문이 다시 들어오게 한다.

project-context의 경로 도우미로 기록 위치를 찾는다. Git 저장소가 아니거나 기록이 없어도
세션 시작을 막지 않도록 항상 0으로 끝난다.
"""
import json
import re
from pathlib import Path
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "skills" / "project-context" / "scripts"))
from resolve_project import resolve_project  # noqa: E402

FILES = ("pitfalls.md", "decisions.md")
LIMIT = 4500  # additionalContext 전체 글자 수. 세션 시작 컨텍스트를 줄이려고 Claude Code 상한(10,000자)보다 훨씬 작게 둔다.
PITFALLS_SHARE = 2500  # 결정이 자리를 다 쓰지 않도록 교정에 먼저 주는 몫
HEADLINE = 110  # 항목 한 줄 요약의 최대 글자 수
EVIDENCE = re.compile(r" \((교정|다시|사용자 결정|근거|지시|에이전트 보고)")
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


def shown_state(session_id):
    """select_knowledge.py가 이 세션에서 이미 전문을 넣은 항목을 적어 두는 파일."""
    session = re.sub(r"[^A-Za-z0-9_-]", "", str(session_id or "")) or "default"
    return Path(tempfile.gettempdir()) / "claude-knowledge-shown-{}".format(session)


def headline(item):
    """항목의 첫 줄을 한 줄 요약으로 줄인다. 교정은 '상황 → 할 일'만 남기고, 인용 근거는 뺀다."""
    text = item.splitlines()[0][2:].strip()
    if "할 일:" in text:
        situation = text.split(" · ")[0]
        text = "{} → {}".format(situation, text.split("할 일:", 1)[1].strip())
    match = EVIDENCE.search(text)
    if match:
        text = text[:match.start()]
    if len(text) > HEADLINE:
        text = text[:HEADLINE - 1] + "…"
    return "- " + text


def fit(text, room):
    """room 글자 안에 들어가는 요약 목록과 빠진 항목 수. 기록은 뒤에 덧붙이므로 뒤(최근)부터 고른다."""
    items = entries(text)
    if not items:
        return text[:room], 0
    kept = []
    for line in reversed([headline(item) for item in items]):
        if len(line) + 1 > room:
            break
        kept.append(line)
        room -= len(line) + 1
    return "\n".join(reversed(kept)), len(items) - len(kept)


def main():
    try:
        event = json.load(sys.stdin)
    except json.JSONDecodeError:
        return
    if not isinstance(event, dict):
        return
    if event.get("source") == "compact":
        # 압축하면 넣어 둔 전문이 컨텍스트에서 사라진다. 관련 요청이 오면 다시 넣게 한다.
        shown_state(event.get("session_id")).unlink(missing_ok=True)
    lines = []
    transcript = event.get("transcript_path")
    if transcript:
        lines.append("이 세션의 transcript: {}".format(transcript))
    try:
        knowledge = Path(resolve_project(event.get("cwd") or ".")["memory_dir"]) / "knowledge"
    except (ValueError, OSError):
        knowledge = None
    header = "이전 세션에서 사용자가 교정한 것과 내린 결정의 한 줄 요약이다. 관련 영역을 다루기 전에 아래 파일에서 그 항목 전문을 읽고 계획과 구현에 반영한다."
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
            block.append("최근 항목만 실었다. 앞선 {}개는 이 파일에만 있다.".format(omitted))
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
