#!/usr/bin/env python3
"""UserPromptSubmit hook: 이 요청과 관련 있는 knowledge 기록의 전문을 컨텍스트에 넣는다.

SessionStart는 항목마다 한 줄 요약만 싣고 전문은 Claude가 파일을 열어 읽게 하는데, 실제로는 거의 열지 않는다.
여기서는 항목마다 "이 요청이 이 기록에 달려 있는가"를 TypeSafe Jev에 물어, 확률이 높은 항목의 전문을 확률과 함께 넣는다.
이때 사용자 요청과 기록 항목이 TypeSafe로 나간다. 한 세션에서 이미 넣은 항목은 다시 넣지 않고, 압축 뒤에는 load_knowledge.py가 그 목록을 지워 다시 넣게 한다.

TYPESAFE_API_KEY가 없으면 아무것도 하지 않는다. 호출이 실패하면 '관련 없음'으로 넘기지 않고 실패했다고 알린다. hook 제한 시간을 넘겨 끊긴 경우만은 알리지 못한다.
프롬프트를 막지 않도록 항상 0으로 끝난다.
"""
import hashlib
import json
import os
from pathlib import Path
import sys
import urllib.request

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "skills" / "project-context" / "scripts"))
from load_knowledge import FILES, entries, shown_state  # noqa: E402
from resolve_project import resolve_project  # noqa: E402

ENDPOINT = "https://api.typesafe.ai/v1/systemone"
MODEL = "jev-1.14.0"
TIMEOUT = 6  # 초. settings의 hook timeout(10초)보다 짧아야 실패를 알릴 수 있다
THRESHOLD = 0.7
TOP = 3  # 막연한 요청은 수십 항목이 기준을 넘는다. 확률 높은 순으로 이만큼만 넣는다
MIN_PROMPT = 20  # "응", "커밋해" 같은 짧은 답은 무엇에 관한 요청인지 알 수 없다
PROMPT_LIMIT = 3000
ENTRY_LIMIT = 400

# 질문 문구는 여기에만 둔다. 고칠 때는 과거 세션으로 다시 측정한다.
INSTRUCTIONS = "Does carrying out `user_request` correctly depend on this project record?\nRecord: "
CRITERIA = {
    "true": "The request works in the situation or area the record is about, so ignoring the record could repeat its mistake or contradict its decision.",
    "false": "The request is about something else and can be done correctly without this record.",
}


def _post(body, key):
    request = urllib.request.Request(ENDPOINT, data=body, headers={
        "Authorization": "Bearer " + key, "Content-Type": "application/json"})
    with urllib.request.urlopen(request, timeout=TIMEOUT) as response:
        return json.load(response)


def clip(text, limit):
    """넘치면 가운데를 자른다. 붙여 넣은 글이 길어도 사람이 직접 쓴 말은 대개 맨 앞이나 맨 뒤에 있다."""
    if len(text) <= limit:
        return text
    return text[:limit // 2] + "…" + text[-(limit - limit // 2):]


def relevant(prompt, items, key, post=_post):
    """[(확률, 항목)]을 확률 높은 순으로, 기준을 넘는 것만 TOP개까지 돌려준다. 호출이 실패하면 예외를 그대로 올린다."""
    questions = {"e{}".format(i): {"type": "noul", "instructions": INSTRUCTIONS + clip(item, ENTRY_LIMIT), "criteria": CRITERIA}
                 for i, item in enumerate(items)}
    body = json.dumps({"model": MODEL, "state": {"user_request": clip(prompt, PROMPT_LIMIT)}, "questions": questions}).encode()
    answers = post(body, key)["answers"]
    scored = [(float(answers["e{}".format(i)]["noul"]), item) for i, item in enumerate(items)]
    return sorted((pair for pair in scored if pair[0] >= THRESHOLD), key=lambda pair: -pair[0])[:TOP]


def digest(item):
    return hashlib.sha256(item.encode()).hexdigest()[:16]


def read_items(knowledge):
    items = []
    for name in FILES:
        try:
            items += entries((knowledge / name).read_text(encoding="utf-8"))
        except (OSError, UnicodeError):
            continue
    return items


def context(prompt, items, state, key, post=_post):
    """컨텍스트에 넣을 글. 넣을 것이 없으면 None. state 파일에는 이 세션에서 이미 넣은 항목을 적는다."""
    try:
        shown = set(state.read_text().split())
    except OSError:
        shown = set()
    fresh = [item for item in items if digest(item) not in shown]
    if not fresh:
        return None
    try:
        picked = relevant(prompt, fresh, key, post)
    except Exception as error:  # 네트워크·응답 형식 오류 모두 실패로 알린다
        return ("이 요청과 관련 있는 이전 교정·결정을 TypeSafe Jev로 고르지 못했다({}). 관련 없다는 뜻이 아니다. "
                "세션 시작 때 받은 요약에서 관련 항목이 보이면 그 파일에서 전문을 읽는다.").format(
                    "{}: {}".format(type(error).__name__, error)[:120])
    if not picked:
        return None
    try:
        state.write_text(" ".join(sorted(shown | {digest(item) for _, item in picked})))
    except OSError:
        pass
    lines = ["이 요청과 관련 있다고 TypeSafe Jev가 고른 이전 교정·결정의 전문이다(괄호는 관련 확률). 계획과 구현에 반영한다."]
    lines += ["- ({:.2f}) {}".format(score, item[2:]) for score, item in picked]
    return "\n".join(lines)


def main():
    try:
        event = json.load(sys.stdin)
    except json.JSONDecodeError:
        return
    key = os.environ.get("TYPESAFE_API_KEY")
    prompt = event.get("prompt") if isinstance(event, dict) else None
    if not key or not isinstance(prompt, str) or len(prompt.strip()) < MIN_PROMPT or prompt.startswith("/"):
        return
    try:
        knowledge = Path(resolve_project(event.get("cwd") or ".")["memory_dir"]) / "knowledge"
    except (ValueError, OSError):
        return
    items = read_items(knowledge)
    if not items:
        return
    text = context(prompt, items, shown_state(event.get("session_id")), key)
    if text:
        print(json.dumps({"hookSpecificOutput": {"hookEventName": "UserPromptSubmit", "additionalContext": text}},
                         ensure_ascii=False))


if __name__ == "__main__":
    main()
