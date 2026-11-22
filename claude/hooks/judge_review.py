#!/usr/bin/env python3
"""SubagentStop hook: 리뷰 지적을 반영할지와 재리뷰할지를 TypeSafe Jev가 정해 리뷰 보고 끝에 붙이게 한다.

리뷰어(work-reviewer·code-reviewer)가 끝나려 할 때 보고의 `### 지적 N` 단위로 "사용자가 맡긴 작업 범위 안인가"와
"정확성 결함인가"를 Jev에 묻는다. 그다음 끝내기를 한 번 막고, 보고를 그대로 다시 적은 뒤 끝에 판정 블록을 붙이게 한다.
SubagentStop의 additionalContext는 메인이 아니라 서브에이전트에 가고, 메인은 서브에이전트의 마지막 메시지만 받기 때문이다.
이때 메인 세션의 사람 메시지, 리뷰 요청문, 지적 내용이 TypeSafe로 나간다.

TYPESAFE_API_KEY가 없거나 지적 제목이 없으면 아무것도 하지 않는다. 호출이 실패하면 판정하지 못했다고 붙이게 한다.
"""
import json
import os
from pathlib import Path
import re
import sys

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


def decision(event, key, post=None):
    """끝내기를 막을 이유. 판정할 것이 없으면 None."""
    post = post or _post
    if event.get("agent_type") not in REVIEWERS or event.get("stop_hook_active"):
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
    return ("방금 쓴 보고를 한 글자도 바꾸지 말고 전체를 그대로 다시 적은 뒤, 맨 끝에 아래 블록을 그대로 붙여 끝낸다. "
            "메인은 마지막 메시지만 받는다.\n\n" + block)


def main():
    try:
        event = json.load(sys.stdin)
    except json.JSONDecodeError:
        return
    key = os.environ.get("TYPESAFE_API_KEY")
    if not key or not isinstance(event, dict):
        return
    reason = decision(event, key)
    if reason:
        print(json.dumps({"decision": "block", "reason": reason}, ensure_ascii=False))


if __name__ == "__main__":
    main()
