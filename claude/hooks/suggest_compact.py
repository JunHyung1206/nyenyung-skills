#!/usr/bin/env python3
"""UserPromptSubmit hook: 대화 컨텍스트가 커지면 Claude가 작업 경계에서 /compact나 새 세션을 제안하게 한다.

컨텍스트 크기는 transcript의 마지막 assistant usage로 잰다. transcript 형식은 문서화되지 않아
바뀔 수 있으므로, 읽지 못하면 알리지 않고 넘어간다. 같은 구간에서는 한 번만 알리고,
compact로 기준 아래로 내려가면 다시 처음부터 센다. 프롬프트를 막지 않도록 항상 0으로 끝난다.
"""
import json
import os
from pathlib import Path
import re
import sys
import tempfile

THRESHOLD = 200_000
INTERVAL = 100_000
TAIL_BYTES = 2_000_000


def context_tokens(transcript):
    with open(transcript, "rb") as f:
        f.seek(0, os.SEEK_END)
        f.seek(max(0, f.tell() - TAIL_BYTES))
        lines = f.read().splitlines()
    for line in reversed(lines):
        try:
            record = json.loads(line)
        except (ValueError, UnicodeError):
            continue
        if not isinstance(record, dict) or record.get("isSidechain"):
            continue
        message = record.get("message")
        usage = message.get("usage") if isinstance(message, dict) else None
        if not isinstance(usage, dict):
            continue
        total = sum(usage.get(key) or 0 for key in
                    ("input_tokens", "cache_read_input_tokens", "cache_creation_input_tokens"))
        if total > 0:
            return total
    return 0


def main():
    try:
        event = json.load(sys.stdin)
    except json.JSONDecodeError:
        return
    if not isinstance(event, dict) or not event.get("transcript_path"):
        return
    try:
        tokens = context_tokens(event["transcript_path"])
    except (OSError, TypeError, ValueError):
        return
    bucket = (tokens - THRESHOLD) // INTERVAL if tokens >= THRESHOLD else -1
    session = re.sub(r"[^A-Za-z0-9_-]", "", str(event.get("session_id") or "")) or "default"
    state = Path(tempfile.gettempdir()) / "claude-compact-bucket-{}".format(session)
    try:
        last = int(state.read_text())
    except (OSError, ValueError):
        last = -1
    # 기준 위에서 잠시 줄어든 것은 같은 대화로 보고, 기준 아래로 내려갔을 때만 처음부터 센다.
    if bucket == last or -1 < bucket < last:
        return
    try:
        state.write_text(str(bucket))
    except OSError:
        return
    if bucket == -1:
        return
    print(json.dumps({"hookSpecificOutput": {"hookEventName": "UserPromptSubmit", "additionalContext": (
        "현재 대화 컨텍스트가 약 {}k 토큰이다. 이 요청이 앞의 작업과 무관하면 새 세션이나 /clear를 사용자에게 한 줄로 제안한다. "
        "같은 작업의 단계가 끝난 경계라면 `/compact <요약에 살릴 것>` 한 줄을 사용자가 그대로 붙여 넣게 코드 블록으로 준다. "
        "살릴 것에는 공통 요약 지침에 없는 이 작업만의 것(예: 고치던 버그의 재현 조건과 시도한 방법, 정한 설계와 남은 단계)을 적는다. "
        "작업 중간이면 제안하지 않는다.").format(tokens // 1000)}}, ensure_ascii=False))


if __name__ == "__main__":
    main()
