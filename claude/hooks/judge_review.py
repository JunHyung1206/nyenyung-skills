#!/usr/bin/env python3
"""리뷰 지적을 반영할지와 재리뷰할지를 TypeSafe Jev가 정해 메인 컨텍스트에 리뷰 결과와 함께 넣는다.

SubagentStop: 리뷰어(work-reviewer·code-reviewer)가 끝나려 할 때 보고의 `### 지적 N` 단위로 "사용자가 맡긴 작업 범위 안인가"와
"정확성 결함인가"를 Jev에 묻고, 판정 블록을 리뷰어의 agent_id 이름으로 임시 파일에 둔다. 리뷰어를 막지 않는다.
SubagentStop의 출력은 메인이 아니라 서브에이전트에 가므로, 예전처럼 막으면 리뷰어가 보고 전체를 다시 적느라 시간이 들었다.
UserPromptSubmit: 리뷰어가 끝나면 하네스가 메인에 넣는 <task-notification>의 <task-id>가 agent_id다. 맡겨 둔 판정이 있으면
additionalContext로 넣고 파일을 지운다. PostToolUse(Agent): 결과를 바로 돌려준 동기 호출이면 tool_response의 agentId로 같은 일을 한다.
SubagentStop에서 메인 세션의 사람 메시지, 리뷰 요청문, 지적 내용이 TypeSafe로 나간다.

TYPESAFE_API_KEY가 없거나 지적 제목이 없으면 판정하지 않는다. 호출이 실패하면 판정하지 못했다는 블록을 넣는다.
"""
import json
import os
from pathlib import Path
import re
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "skills" / "project-context" / "scripts"))
# Jev 호출은 hook 제한 시간 안에 실패를 알리도록 6초 timeout인 select_knowledge 것을 쓴다(user_messages 것은 30초에 재시도한다)
from select_knowledge import MODEL, _post  # noqa: E402
from user_messages import clip, fit, human_messages  # noqa: E402

REVIEWERS = {"work-reviewer", "code-reviewer"}
SCOPE_MIN = 0.5  # 이보다 낮으면 범위 밖. 섀도에서 brief를 함께 넣었을 때 3%가 걸렸고 대부분 지적이 아닌 메모였다
CORRECTNESS_MIN = 0.8  # 이 이상이면 정확성 결함. 0.5~0.8에는 구조·배포 절차 지적이 섞였다
MESSAGE_LIMIT = 800
STATE_LIMIT = 3000
FINDING_LIMIT = 1200
PENDING_DIR = Path(tempfile.gettempdir()) / "claude-jev-review"
# 서브에이전트가 끝나면 하네스가 메인에 넣는 알림의 작업 id. SubagentStop의 agent_id와 같다(2.1.353에서 확인).
TASK_ID = re.compile(r"<task-notification>.*?<task-id>([\w-]+)</task-id>", re.DOTALL)

FINDING = re.compile(r"###\s*지적\s*(\d+)")
HEADING = re.compile(r"#{1,3}\s")

# 질문 문구는 여기에만 둔다. 고칠 때는 과거 리뷰로 다시 측정한다.
QUESTIONS = {
    "scope": ("Does fixing this review finding belong to the work described in `review_brief`, which the user asked for in `user_request`?\nFinding: ",
              {"true": "The finding is about the code, behavior, tests, or docs that this work changed or relies on, so fixing it completes the requested work.",
               "false": "The finding is about code or a feature this work did not touch or need, so fixing it would expand the scope beyond the request."}),
    "correctness": ("Does this review finding report a correctness defect?\nFinding: ",
                    {"true": "It says the code behaves wrongly: wrong output, lost or corrupted data, broken failure handling, a race, or a security or authorization hole.",
                     "false": "It is about tests, structure, naming, wording, docs, or style, and the code's behavior would stay the same."}),
}


def findings(report):
    """[(번호, 지적 글)]. `### 지적 N` 제목부터 다음 제목 전까지를 한 지적으로 본다. 코드 블록 안의 `# 주석`은 제목이 아니다."""
    found, current, fenced = [], None, False
    for line in report.splitlines():
        if line.lstrip().startswith("```"):
            fenced = not fenced
        elif not fenced and HEADING.match(line):
            if current:
                found.append(current)
            match = FINDING.match(line)
            current = (match.group(1), [line]) if match else None
            continue
        if current:
            current[1].append(line)
    if fenced:
        raise ValueError("코드 블록이 닫히지 않아 그 뒤 지적을 나눌 수 없다")
    if current:
        found.append(current)
    return [(number, "\n".join(lines).strip()) for number, lines in found]


def judge(items, user_request, review_brief, key, post):
    """지적마다 {"scope": p, "correctness": p}. 호출이 실패하면 예외를 그대로 올린다."""
    questions = {"{}{}".format(name, i): {"type": "noul", "instructions": instructions + clip(text, FINDING_LIMIT), "criteria": criteria}
                 for i, (_, text) in enumerate(items) for name, (instructions, criteria) in QUESTIONS.items()}
    body = json.dumps({"model": MODEL, "state": {"user_request": user_request, "review_brief": review_brief},
                       "questions": questions}).encode()
    answers = post(body, key)["answers"]
    return [{name: float(answers["{}{}".format(name, i)]["noul"]) for name in QUESTIONS} for i in range(len(items))]


def verdict(items, scores):
    lines = ["## Jev 판정",
             "지적을 고칠지와 재리뷰할지는 TypeSafe Jev가 정했다(괄호는 확률). 정확성 결함 확률은 동작·데이터·실패 처리에 관한 지적일 확률이지 지적이 사실일 확률이 아니다. "
             "메인은 범위 안 지적이 사실인지만 코드로 확인하고, 사실이면 고친다."]
    rereview = []
    for (number, _), score in zip(items, scores):
        if score["scope"] < SCOPE_MIN:
            lines.append("- 지적 {}: 범위 밖({:.2f}) → 고치지 않고 남은 지적으로 보고한다".format(number, score["scope"]))
            continue
        correct = score["correctness"] >= CORRECTNESS_MIN
        if correct:
            rereview.append(number)
        lines.append("- 지적 {}: 범위 안({:.2f}) · 정확성 결함 {}({:.2f}) → 사실이면 고친다".format(
            number, score["scope"], "맞음" if correct else "아님", score["correctness"]))
    if rereview:
        lines.append("재리뷰: 지적 {}을 고치면 같은 리뷰를 다시 받는다(같은 리뷰는 2회까지).".format("·".join(rereview)))
    else:
        lines.append("재리뷰: 받지 않는다.")
    return "\n".join(lines)


def user_request(transcript):
    try:
        with open(transcript, encoding="utf-8", errors="replace") as lines:
            messages = human_messages(lines)
    except (OSError, TypeError):
        return ""
    return clip("\n---\n".join(fit(message["text"], MESSAGE_LIMIT) for message in messages), STATE_LIMIT, keep="ends")


def review_brief(agent_transcript):
    """서브에이전트 transcript의 첫 기록이 메인이 넘긴 리뷰 요청문이다."""
    try:
        with open(agent_transcript, encoding="utf-8", errors="replace") as lines:
            content = (json.loads(next(lines, "{}")).get("message") or {}).get("content")
    except (OSError, TypeError, ValueError, AttributeError):
        return ""
    if isinstance(content, list):
        content = "\n".join(part.get("text", "") for part in content if isinstance(part, dict))
    return clip(content, STATE_LIMIT, keep="ends") if isinstance(content, str) else ""


def judgment(event, key, post=None):
    """리뷰어가 끝날 때의 판정 블록. 판정할 것이 없으면 None."""
    post = post or _post
    if event.get("agent_type") not in REVIEWERS:
        return None
    report = event.get("last_assistant_message") or ""
    if not any(FINDING.match(line) for line in report.splitlines()):
        return None
    try:
        items = findings(report)
        if not items:
            return None
        numbers = [number for number, _ in items]
        if len(set(numbers)) != len(numbers):
            raise ValueError("지적 번호가 겹친다: " + ", ".join(numbers))
        block = verdict(items, judge(items, user_request(event.get("transcript_path")),
                                     review_brief(event.get("agent_transcript_path")), key, post))
    except Exception as error:  # 네트워크·응답 형식 오류 모두 실패로 알린다
        block = "## Jev 판정\nJev로 판정하지 못했다({}). 메인은 지적을 고칠지와 재리뷰할지를 직접 판단한다.".format(
            "{}: {}".format(type(error).__name__, error)[:120])
    return block


def pending(agent_id):
    """agent_id의 판정을 맡겨 두는 파일. id가 없으면 None."""
    safe = re.sub(r"[^A-Za-z0-9_-]", "", str(agent_id or ""))
    return PENDING_DIR / "{}.md".format(safe) if safe else None


def store(event, key, post=None):
    path = pending(event.get("agent_id"))
    block = judgment(event, key, post) if path else None
    if block:
        PENDING_DIR.mkdir(exist_ok=True)
        path.write_text("{}\n{}".format(event["agent_type"], block), encoding="utf-8")


def deliver(agent_ids):
    """맡겨 둔 판정을 꺼내 메인에 넣을 글로 만들고 파일을 지운다. 없으면 None."""
    parts = []
    for path in filter(None, map(pending, agent_ids)):
        try:
            reviewer, block = path.read_text(encoding="utf-8").split("\n", 1)
            path.unlink()
        except (OSError, ValueError):
            continue
        parts.append("방금 돌아온 {} 리뷰 결과의 Jev 판정이다. 지적 번호는 그 보고의 `### 지적 N`을 가리킨다.\n\n{}".format(
            reviewer, block))
    return "\n\n".join(parts) or None


def main():
    try:
        event = json.load(sys.stdin)
    except json.JSONDecodeError:
        return
    if not isinstance(event, dict):
        return
    name = event.get("hook_event_name")
    if name == "SubagentStop":
        key = os.environ.get("TYPESAFE_API_KEY")
        if key:
            store(event, key)
        return
    if name == "UserPromptSubmit":
        agent_ids = TASK_ID.findall(event.get("prompt") or "")
    elif name == "PostToolUse":
        response = event.get("tool_response")
        agent_ids = [response.get("agentId")] if isinstance(response, dict) and response.get("status") == "completed" else []
    else:
        return
    context = deliver(agent_ids)
    if context:
        print(json.dumps({"hookSpecificOutput": {"hookEventName": name, "additionalContext": context}}, ensure_ascii=False))


if __name__ == "__main__":
    main()
