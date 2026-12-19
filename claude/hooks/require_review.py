#!/usr/bin/env python3
"""Stop hook: 이번 턴에 코드 파일을 고치고 리뷰 결과를 받지 않았으면 Stop을 한 번 막는다.

AGENTS.md는 다단계 목표·위험 변경·사용자가 리뷰를 요청한 작업의 최종 보고 전에 리뷰어를 부르게 하지만,
문장만으로는 코드를 고친 세션의 약 3분의 1에서 빠졌다. 그 밖의 한 단계짜리 변경은 메인이 review-standards.md로 직접 점검한다.
어느 경우인지는 transcript로 가릴 수 없어, 첫 수정 뒤에 리뷰어 결과도 review-standards.md를 Read한 기록도 없을 때 막는다. 이 hook은 사람이 보낸 마지막 메시지 뒤로 프로젝트 안의
코드 파일을 Edit·Write·MultiEdit·NotebookEdit으로 고쳤거나 implementer 서브에이전트에 구현을 맡겼는데, 그 첫 수정이나 위임 뒤에 부른 work-reviewer·code-reviewer 가운데
결과가 돌아왔거나 아직 돌고 있는 것이 없고 review-standards.md를 Read하지도 않았으면 막고 이유를 돌려준다. AGENTS.md가 결과 없이 끝난 리뷰를 하지 않은 것으로
보기 때문에, 오류로 끝난 호출, 결과 레코드가 없는 호출, 백그라운드로 돌다 failed·killed·stopped로 끝난 호출은 세지 않는다.
백그라운드 리뷰가 아직 돌고 있으면 막지 않는다. 끝나면 하네스가 Claude를 다시 깨우고, 그 뒤의 Stop에서 다시 본다.
작업 중간이거나 사용자가 리뷰를 빼라고 했으면 Claude가 그 이유를 한 줄 밝히고 마치면 된다.
stop_hook_active이면 다시 막지 않는다. Bash로 고친 파일과 cwd 밖의 파일은 보지 않는다.
origin이 없는 예전 형식의 user 기록도 사람 메시지로 보고 턴 경계로 센다.
transcript 형식은 문서화되지 않아 읽지 못하면 막지 않고, 언제나 0으로 끝난다.
"""
import json
import os
import re
import sys

EDIT_TOOLS = {"Edit", "Write", "MultiEdit", "NotebookEdit"}
REVIEWERS = {"work-reviewer", "code-reviewer"}
# 한 단계짜리 변경에서 메인이 diff를 직접 점검할 때 읽는 기준 파일
STANDARDS = "review-standards.md"
# 구현을 맡는 서브에이전트. 그 수정은 서브에이전트 로그에만 남으므로 맡긴 호출을 코드 수정으로 본다.
IMPLEMENTER = "implementer"
CODE_SUFFIXES = (".py", ".java", ".kt", ".kts", ".gradle", ".ts", ".tsx", ".js", ".jsx", ".mjs", ".cjs",
                 ".go", ".rs", ".sql", ".swift", ".rb", ".cs", ".c", ".cc", ".cpp", ".h", ".vue",
                 ".svelte", ".sh", ".ipynb")
# 백그라운드 서브에이전트가 끝나면 하네스가 넣는 알림 하나에서 호출 id와 상태를 읽는다.
NOTIFICATION = re.compile(r"<tool-use-id>([\w-]+)</tool-use-id>.*?<status>(\w+)</status>", re.DOTALL)
REASON = (
    "이번 턴에 코드 파일을 고쳤거나 implementer에 구현을 맡겼는데 그 뒤로 work-reviewer나 code-reviewer의 리뷰 결과를 받지 않았다 "
    "(부르지 않았거나, 부른 리뷰가 결과 없이 오류·중단으로 끝났다), review-standards.md로 직접 점검하지도 않았다. "
    "다단계 목표의 최종 보고이거나, code-reviewer 대상인 위험 변경이거나, 사용자가 리뷰를 요청한 작업이면 AGENTS.md대로 "
    "리뷰어를 부르고 확인된 지적을 반영한 뒤 보고한다. 그 밖의 한 단계짜리 코드 변경이면 review-standards.md를 읽고 diff를 "
    "직접 점검한 뒤 보고한다. 작업 중간 보고이거나 사용자가 리뷰를 빼라고 했으면 그 이유를 한 줄 밝히고 그대로 마친다."
)


def is_human_prompt(record):
    if record.get("type") != "user" or record.get("isMeta") or record.get("isSidechain"):
        return False
    origin = record.get("origin")
    if isinstance(origin, dict) and origin.get("kind") != "human":
        return False
    content = (record.get("message") or {}).get("content")
    if isinstance(content, str):
        return bool(content.strip())
    return isinstance(content, list) and any(
        isinstance(b, dict) and b.get("type") == "text" for b in content) and not any(
        isinstance(b, dict) and b.get("type") == "tool_result" for b in content)


def tool_uses(record):
    if record.get("type") != "assistant" or record.get("isSidechain"):
        return []
    content = (record.get("message") or {}).get("content")
    if not isinstance(content, list):
        return []
    return [b for b in content if isinstance(b, dict) and b.get("type") == "tool_use"]


def is_project_code(path, project):
    if not isinstance(path, str) or not path.endswith(CODE_SUFFIXES):
        return False
    real = os.path.realpath(path)
    return real == project or real.startswith(project + os.sep)


def review_outcomes(record, calls):
    """이 레코드가 알려 주는 리뷰어 호출의 상태를 (호출 id, completed·running·failed)로 낸다."""
    if record.get("type") == "assistant":
        return
    content = (record.get("message") or {}).get("content")
    outcome = record.get("toolUseResult")
    launched = isinstance(outcome, dict) and (outcome.get("isAsync") or outcome.get("status") == "async_launched")
    for block in content if isinstance(content, list) else ():
        if isinstance(block, dict) and block.get("type") == "tool_result" and block.get("tool_use_id") in calls:
            yield block["tool_use_id"], "failed" if block.get("is_error") else "running" if launched else "completed"
    for text in notification_texts(record):
        # 알림마다 따로 읽어, 잘린 알림의 id가 다음 알림의 상태와 짝지어지지 않게 한다.
        for notification in text.split("<task-notification>")[1:]:
            found = NOTIFICATION.search(notification)
            if found and found.group(1) in calls:
                yield found.group(1), "completed" if found.group(2) == "completed" else "failed"


def notification_texts(record):
    """하네스가 알림을 실어 보내는 자리의 글. 대기 중에 오면 user 레코드의 문자열 content로,
    작업 중에 오면 queue-operation의 content와 attachment의 prompt로 남는다.
    도구 출력이나 요청 사본에 인용된 알림 글자는 알림이 아니므로 읽지 않는다."""
    attachment = record.get("attachment")
    for text in ((record.get("message") or {}).get("content") if record.get("type") == "user" else None,
                 record.get("content") if record.get("type") == "queue-operation" else None,
                 attachment.get("prompt") if isinstance(attachment, dict) else None):
        if isinstance(text, str):
            yield text


def needs_review(records, project):
    start = max((i for i, r in enumerate(records) if is_human_prompt(r)), default=0)
    edited = checked = False
    calls = {}  # 첫 수정 뒤에 부른 리뷰어 호출의 tool_use id -> 마지막으로 확인한 상태
    for record in records[start:]:
        for use in tool_uses(record):
            inputs = use.get("input") if isinstance(use.get("input"), dict) else {}
            if use.get("name") in EDIT_TOOLS and is_project_code(
                    inputs.get("file_path") or inputs.get("notebook_path"), project):
                edited = True
            elif use.get("name") == "Agent" and inputs.get("subagent_type") == IMPLEMENTER:
                edited = True
            elif (edited and use.get("name") == "Agent" and inputs.get("subagent_type") in REVIEWERS
                  and isinstance(use.get("id"), str)):
                calls[use["id"]] = "no result"
            elif edited and use.get("name") == "Read" and str(inputs.get("file_path", "")).endswith(STANDARDS):
                checked = True
        for call, state in list(review_outcomes(record, calls)):
            calls[call] = state
    return edited and not checked and not any(state in ("completed", "running") for state in calls.values())


def main():
    try:
        event = json.load(sys.stdin)
    except json.JSONDecodeError:
        return
    if not isinstance(event, dict) or event.get("stop_hook_active"):
        return
    transcript, cwd = event.get("transcript_path"), event.get("cwd")
    if not isinstance(transcript, str) or not isinstance(cwd, str) or not cwd:
        return
    records = []
    try:
        with open(transcript, encoding="utf-8", errors="replace") as f:
            for line in f:
                try:
                    record = json.loads(line)
                except ValueError:
                    continue
                if isinstance(record, dict):
                    records.append(record)
    except (OSError, ValueError):
        return
    if needs_review(records, os.path.realpath(cwd)):
        print(json.dumps({"decision": "block", "reason": REASON}, ensure_ascii=False))


if __name__ == "__main__":
    main()
