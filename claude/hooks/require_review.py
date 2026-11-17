#!/usr/bin/env python3
"""Stop hook: 이번 턴에 코드 파일을 고치고 리뷰어를 부르지 않았으면 Stop을 한 번 막는다.

AGENTS.md는 코드를 바꾼 작업의 최종 보고 전에 work-reviewer를 부르게 하지만, 문장만으로는
코드를 고친 세션의 약 3분의 1에서 빠졌다. 이 hook은 사람이 보낸 마지막 메시지 뒤로 프로젝트 안의
코드 파일을 Edit·Write·MultiEdit·NotebookEdit으로 고쳤는데, 그 첫 수정 뒤에 work-reviewer·code-reviewer 호출이 없으면
막고 이유를 돌려준다. 작업 중간이거나 리뷰를 뺄 이유가 있으면 Claude가 그 이유를 밝히고 마치면 된다.
stop_hook_active이면 다시 막지 않는다. Bash로 고친 파일과 cwd 밖의 파일은 보지 않는다.
origin이 없는 예전 형식의 user 기록도 사람 메시지로 보고 턴 경계로 센다.
transcript 형식은 문서화되지 않아 읽지 못하면 막지 않고, 언제나 0으로 끝난다.
"""
import json
import os
import sys

EDIT_TOOLS = {"Edit", "Write", "MultiEdit", "NotebookEdit"}
REVIEWERS = {"work-reviewer", "code-reviewer"}
CODE_SUFFIXES = (".py", ".java", ".kt", ".kts", ".gradle", ".ts", ".tsx", ".js", ".jsx", ".mjs", ".cjs",
                 ".go", ".rs", ".sql", ".swift", ".rb", ".cs", ".c", ".cc", ".cpp", ".h", ".vue",
                 ".svelte", ".sh", ".ipynb")
REASON = (
    "이번 턴에 코드 파일을 고쳤는데 그 뒤로 work-reviewer나 code-reviewer를 부르지 않았다. "
    "이 응답이 작업의 최종 보고라면 AGENTS.md대로 리뷰어를 부르고 확인된 지적을 반영한 뒤 보고한다. "
    "작업 중간 보고이거나, 사용자가 리뷰를 빼라고 했거나, 리뷰가 필요 없는 변경이면 그 이유를 한 줄 밝히고 그대로 마친다."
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


def needs_review(records, project):
    start = max((i for i, r in enumerate(records) if is_human_prompt(r)), default=0)
    edited = False
    for record in records[start:]:
        for use in tool_uses(record):
            inputs = use.get("input") if isinstance(use.get("input"), dict) else {}
            if use.get("name") in EDIT_TOOLS and is_project_code(
                    inputs.get("file_path") or inputs.get("notebook_path"), project):
                edited = True
            elif edited and use.get("name") == "Agent" and inputs.get("subagent_type") in REVIEWERS:
                return False
    return edited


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
