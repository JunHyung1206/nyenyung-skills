#!/usr/bin/env python3
"""세션 transcript에서 사람이 쓴 메시지만 번호를 붙여 출력한다.

distiller가 사용자 원문을 transcript에서 여러 번 grep하지 않고 이 목록 하나에서 찾게 한다.
`--jev`를 주면 메시지마다 교정인지·결정인지를 TypeSafe Jev에 물어 확률을 붙인다.
이때 메시지와 바로 앞 어시스턴트 답의 끝부분이 TypeSafe로 나간다.
transcript 형식은 문서화되지 않아 바뀔 수 있으므로, 읽지 못한 줄은 건너뛴다.
"""
import argparse
from concurrent.futures import ThreadPoolExecutor
import json
import os
import re
import sys
import time
import urllib.error
import urllib.request

ENDPOINT = "https://api.typesafe.ai/v1/systemone"
MODEL = "jev-1.14.0"
MESSAGE_LIMIT = 4000
BEFORE_LIMIT = 1500
PASTE_LIMIT = 1000
PRINT_LIMIT = 1000
SHOW_LIMIT = 4000

# 질문 문구는 여기에만 둔다. 고칠 때는 과거 세션으로 다시 측정한다.
QUESTIONS = {
    "correction": {
        "type": "noul",
        "instructions": "In `user_message`, does the user object to something the assistant did or said in `assistant_before`?",
        "criteria": {
            "true": "The user says the assistant misunderstood, made a mistake, missed something, or should have done it another way.",
            "false": "The user gives a new request, answers a question, approves, shares material, or asks something without objecting.",
        },
    },
    "decision": {
        "type": "noul",
        "instructions": "In `user_message`, does the user settle how the work or the product should be done?",
        "criteria": {
            "true": "The user picks an option, approves a proposal from `assistant_before`, or states a rule or direction to follow from now on.",
            "false": "The user asks a question, shares material, reports a result, or requests work without choosing how it should be done.",
        },
    },
}

PASTED = re.compile(r"(<pasted_content[^>]*>)(.*?)(</pasted_content[^>]*>)", re.S)
COMMAND_ARGS = re.compile(r"<command-args>(.*?)</command-args>", re.S)
# 하네스가 사용자 메시지 앞뒤에 붙이는 안내. 사람이 쓴 글이 아니다.
REMINDER = re.compile(r"<system-reminder>.*?</system-reminder>", re.S)
# 앱이 사람 메시지 앞에 붙이는 문맥 블록(<artifact-view-context>, <launch-selected-element> 등). 그 뒤의 글이 사람이 쓴 것이다.
LEADING_BLOCK = re.compile(r"\A<([a-z][a-z-]*)\b[^>]*>.*?</\1>\s*", re.S)


def question_answers(result):
    """AskUserQuestion에 사용자가 고른 답을 '질문 → 답' 줄로 돌려준다. 다른 도구 결과면 None."""
    if not isinstance(result, dict) or not isinstance(result.get("answers"), dict) or not result["answers"]:
        return None
    notes = result.get("annotations") if isinstance(result.get("annotations"), dict) else {}
    # 고른 선택지의 설명이 결정의 내용인 경우가 많아 함께 남긴다.
    described = {}
    for asked in result.get("questions") or []:
        if isinstance(asked, dict):
            described[asked.get("question")] = {o.get("label"): o.get("description") for o in asked.get("options") or [] if isinstance(o, dict)}
    lines = []
    for question, answer in result["answers"].items():
        line = "{} → {}".format(question, answer)
        options = described.get(question) or {}
        picked = [options[label] for label in str(answer).split(", ") if options.get(label)]
        if picked:
            line += " ({})".format("; ".join(picked))
        note = (notes.get(question) or {}).get("notes") if isinstance(notes.get(question), dict) else None
        lines.append(line + (" (메모: {})".format(note) if note else ""))
    return "\n".join(lines)


def from_human(record):
    """origin이 적힌 기록은 사람이 보낸 것만 통과시킨다. origin이 없는 예전 기록은 아래 글 규칙으로 가른다."""
    return (record.get("origin") or {}).get("kind") in (None, "human")


def human_text(record):
    """사람이 직접 쓴 메시지면 그 글을, 아니면 None을 돌려준다."""
    if record.get("isSidechain") or record.get("isMeta") or record.get("isCompactSummary"):
        return None
    if not from_human(record) or not from_human(record.get("attachment") or {}):
        return None
    if record.get("type") == "attachment":
        attachment = record.get("attachment") or {}
        # 작업 도중 보낸 메시지는 queued_command로 남는다. 서브에이전트 보고 등은 '<'로 시작해 아래에서 걸러진다.
        if attachment.get("type") != "queued_command":
            return None
        text = attachment.get("prompt")
    elif record.get("type") == "user":
        content = (record.get("message") or {}).get("content")
        if isinstance(content, list):
            if any(isinstance(b, dict) and b.get("type") == "tool_result" for b in content):
                return question_answers(record.get("toolUseResult"))
            content = "\n".join(b.get("text", "") for b in content if isinstance(b, dict) and b.get("type") == "text")
        text = content
    else:
        return None
    if not isinstance(text, str):
        return None
    text = REMINDER.sub("", text).strip()
    while not text.startswith(("<command-", "<pasted_content")) and LEADING_BLOCK.match(text):
        text = LEADING_BLOCK.sub("", text, count=1)
    if text.startswith("<command-"):
        args = COMMAND_ARGS.search(text)
        text = args.group(1).strip() if args else ""
    elif text.startswith("<") and not text.startswith("<pasted_content"):
        return None
    if not text or text.startswith("[Request interrupted"):
        return None
    return text


def assistant_text(record):
    if record.get("type") != "assistant" or record.get("isSidechain"):
        return ""
    content = (record.get("message") or {}).get("content")
    if not isinstance(content, list):
        return ""
    return "\n".join(b.get("text", "") for b in content if isinstance(b, dict) and b.get("type") == "text").strip()


def human_messages(lines, until=None):
    """사람 메시지를 [{n, text, before, timestamp}]로 돌려준다. until(ISO 시각)보다 늦은 기록에서 멈춘다."""
    messages = []
    before = ""
    seen = set()
    for line in lines:
        try:
            record = json.loads(line)
        except (ValueError, UnicodeError):
            continue
        if not isinstance(record, dict):
            continue
        # 앞 기록이 같은 uuid로 다시 적힌 구간은 건너뛴다. 두면 같은 메시지가 두 번 나오고, 다시 적힌 답이 before를 덮어쓴다.
        uuid = record.get("uuid")
        if isinstance(uuid, str):
            if uuid in seen:
                continue
            seen.add(uuid)
        if until and record.get("timestamp") and record["timestamp"] > until:
            break
        said = assistant_text(record)
        if said:
            before = said
            continue
        text = human_text(record)
        if text is not None:
            messages.append({"n": len(messages) + 1, "text": text, "before": before, "timestamp": record.get("timestamp")})
    return messages


def clip(text, limit, keep="head"):
    if len(text) <= limit:
        return text
    if keep == "ends":
        return text[:limit // 2] + "…" + text[-(limit - limit // 2):]
    return text[:limit] + "…" if keep == "head" else "…" + text[-limit:]


def shorten_pastes(text, limit=PASTE_LIMIT):
    """붙여 넣은 글을 줄여, 그 뒤에 사용자가 직접 쓴 말이 자르기에 밀려나지 않게 한다."""
    return PASTED.sub(lambda m: m.group(1) + clip(m.group(2), limit) + m.group(3), text)


def fit(text, limit):
    """limit 안에 들어가면 그대로 둔다. 넘치면 사용자가 직접 쓴 말이 남도록 붙여 넣은 글부터 고르게 줄인다.

    그래도 넘치면 가운데를 자른다. 태그 없이 붙여 넣은 긴 글에서 사람이 직접 쓴 말은 대개 맨 앞이나 맨 뒤에 있다."""
    if len(text) <= limit:
        return text
    bodies = [m.group(2) for m in PASTED.finditer(text)]
    if bodies:
        outside = len(text) - sum(len(body) for body in bodies)
        # 줄인 글마다 '…' 한 글자가 붙는다
        text = shorten_pastes(text, max(0, (limit - outside) // len(bodies) - 1))
    return clip(text, limit, keep="ends")


def ask_jev(message, key, post=None):
    """{correction, decision} 확률을 돌려준다. 호출이 실패하면 예외를 그대로 올린다."""
    body = json.dumps({
        "model": MODEL,
        "state": {
            "assistant_before": clip(message["before"], BEFORE_LIMIT, keep="tail"),
            "user_message": clip(shorten_pastes(message["text"]), MESSAGE_LIMIT),
        },
        "questions": QUESTIONS,
    }).encode()
    answer = (post or _post)(body, key)
    return {name: float(answer["answers"][name]["noul"]) for name in QUESTIONS}


def _post(body, key):
    request = urllib.request.Request(ENDPOINT, data=body, headers={
        "Authorization": "Bearer " + key, "Content-Type": "application/json"})
    for attempt in range(3):
        try:
            with urllib.request.urlopen(request, timeout=30) as response:
                return json.load(response)
        except urllib.error.HTTPError as error:
            if error.code != 429 or attempt == 2:
                raise
            time.sleep(2 ** attempt)


def tag(messages, key, post=None):
    """메시지마다 'jev'에 확률을, 실패하면 'jev_error'에 이유를 넣는다. 실패를 '아니오'로 바꾸지 않는다."""
    def one(message):
        try:
            message["jev"] = ask_jev(message, key, post)
        except Exception as error:  # 네트워크·응답 형식 오류 모두 그 메시지의 실패로 표시한다
            message["jev_error"] = "{}: {}".format(type(error).__name__, error)[:200]
        return message
    with ThreadPoolExecutor(max_workers=8) as pool:
        return list(pool.map(one, messages))


def render(messages):
    out = []
    for message in messages:
        head = "[{}]".format(message["n"])
        if "jev" in message:
            head += " 교정 {correction:.2f} · 결정 {decision:.2f}".format(**message["jev"])
        elif "jev_error" in message:
            head += " Jev 실패({})".format(message["jev_error"])
        out.append(head)
        out.append(fit(message["text"], PRINT_LIMIT))
        out.append("")
    return "\n".join(out)


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("transcript")
    parser.add_argument("--jev", action="store_true", help="교정·결정 확률을 TypeSafe Jev로 붙인다")
    parser.add_argument("--show", type=int, metavar="N", help="N번 메시지와 그 바로 앞 어시스턴트 답을 길게(각 4,000자까지) 보여 준다")
    args = parser.parse_args()
    with open(args.transcript, encoding="utf-8", errors="replace") as f:
        messages = human_messages(f)
    if args.show is not None:
        if not 1 <= args.show <= len(messages):
            sys.exit("메시지 번호는 1부터 {}까지다.".format(len(messages)))
        message = messages[args.show - 1]
        print("## 바로 앞 어시스턴트 답\n{}\n\n## [{}] 사용자\n{}".format(
            clip(message["before"], SHOW_LIMIT, keep="tail"), message["n"], fit(message["text"], SHOW_LIMIT)))
        return
    if args.jev:
        key = os.environ.get("TYPESAFE_API_KEY")
        if not key:
            sys.exit("TYPESAFE_API_KEY가 없어 Jev 표시를 할 수 없다. --jev 없이 다시 실행한다.")
        messages = tag(messages, key)
    print(render(messages))


if __name__ == "__main__":
    main()
