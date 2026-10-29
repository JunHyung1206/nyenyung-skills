#!/usr/bin/env python3
"""Flag user turns that correct Claude in one project's Claude Code transcripts, using TypeSafe Jev.

Each turn gets two requests: whether it corrects Claude, and which instruction rule, if any, the user
says Claude failed to follow or repeats ahead of time. Reminders such as "reply in Korean" often do not
read as corrections, so the rule request is not gated on the first. Both kinds are counted per rule.
"""

import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path
import re
import sys
import urllib.error
import urllib.request

API_URL = "https://api.typesafe.ai/v1/systemone"
MODEL = "jev-1.14.0"
REPLY_CHARS = 3000
MESSAGE_CHARS = 3000
YES = 0.7
NO = 0.3
HARNESS = Path(__file__).resolve().parents[3]
DEFAULT_RULES = [HARNESS / "AGENTS.md", HARNESS / "claude" / "CLAUDE.md"]
RULE_NAME_CHARS = 80

QUESTIONS = {
    "corrects_claude": {
        "type": "noul",
        "instructions": "Does `user_message` tell Claude that its work in `claude_reply` was wrong or not what the user wanted?",
        "criteria": {
            "true": "Claude made a mistake or produced something other than what the user asked for, and the user points it out, rejects the result, or asks Claude to undo or redo it.",
            "false": "The user approves the work, answers a question Claude asked, makes a new request that builds on the work, changes their own plan, reports a mistake they made themselves, or declines a suggestion Claude offered.",
        },
    },
}

REMINDER = re.compile(r"<system-reminder>.*?</system-reminder>", re.DOTALL)
SKIPPED_PREFIXES = ("<", "[Request interrupted", "[Image")


def load_rules(paths):
    """Map each bullet of the instruction files to a name made from its opening words."""
    rules = {}
    for path in paths:
        for line in Path(path).read_text(encoding="utf-8").splitlines():
            if not line.startswith("- "):
                continue
            text = line[2:].strip()
            name = text if len(text) <= RULE_NAME_CHARS else text[:RULE_NAME_CHARS].rsplit(" ", 1)[0] + "…"
            rules[name] = text
    return rules


def project_dir(cwd):
    name = re.sub(r"[^A-Za-z0-9]", "-", str(Path(cwd).resolve()))
    root = Path(os.environ.get("CLAUDE_CONFIG_DIR", Path.home() / ".claude"))
    return root / "projects" / name


def text_of(content):
    if isinstance(content, str):
        return content
    if any(part.get("type") == "tool_result" for part in content if isinstance(part, dict)):
        return ""
    return "\n".join(part.get("text", "") for part in content if isinstance(part, dict) and part.get("type") == "text")


def human_text(record):
    if record.get("type") != "user" or record.get("isMeta") or record.get("isSidechain"):
        return ""
    if record.get("isCompactSummary"):
        return ""
    if record.get("origin", {}).get("kind", "human") != "human":
        return ""
    text = REMINDER.sub("", text_of(record.get("message", {}).get("content", ""))).strip()
    return "" if text.startswith(SKIPPED_PREFIXES) else text


def assistant_text(record):
    if record.get("type") != "assistant" or record.get("isSidechain"):
        return ""
    return text_of(record.get("message", {}).get("content", [])).strip()


def turns(path):
    """Yield each human message paired with the latest assistant text before it."""
    reply = ""
    with open(path, encoding="utf-8") as lines:
        for line in lines:
            try:
                record = json.loads(line)
            except json.JSONDecodeError:
                continue
            if text := assistant_text(record):
                reply = text
            elif (message := human_text(record)) and reply:
                yield {
                    "uuid": record.get("uuid"),
                    "session": path.stem,
                    "timestamp": record.get("timestamp"),
                    "claude_reply": reply,
                    "user_message": message,
                }
                reply = ""


def turn_state(turn):
    reply = turn["claude_reply"]
    message = turn["user_message"]
    return {
        "claude_reply": reply if len(reply) <= REPLY_CHARS else "…" + reply[-REPLY_CHARS:],
        "user_message": message if len(message) <= MESSAGE_CHARS else message[:MESSAGE_CHARS] + "…",
    }


def request_body(turn):
    return {"model": MODEL, "state": turn_state(turn), "questions": QUESTIONS}


def rule_body(turn, rules):
    # A separate request keeps the rules from swaying the correction question.
    state = {**turn_state(turn), "rules": list(rules.values())}
    questions = {
        "missed_rule": {
            "type": "noul",
            "instructions": "Does `user_message` point out that Claude did not follow one of the instructions in `rules`?",
            "criteria": {
                "true": "What the user objects to is behavior that one of the listed instructions already covers.",
                "false": "What the user objects to is specific to this task, such as a wrong value, a misread request, or a new preference that no listed instruction covers.",
            },
        },
        "restated_rule": {
            "type": "noul",
            "instructions": "Does `user_message` include an instruction that one of the instructions in `rules` already requires?",
            "criteria": {
                "true": "The user repeats what a listed instruction already says, whether or not Claude has broken it yet.",
                "false": "Every instruction in the message is specific to this task, or gives the approval or choice that a listed instruction asks Claude to wait for.",
            },
        },
        "which_rule": {
            "type": "choice",
            "instructions": "Which instruction in `rules` is `user_message` about?",
            "criteria": rules,
        },
    }
    return {"model": MODEL, "state": state, "questions": questions}


def ask(body, key):
    request = urllib.request.Request(
        API_URL,
        data=json.dumps(body).encode(),
        headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json"},
    )
    with urllib.request.urlopen(request, timeout=60) as response:
        return json.load(response)


def classify(answers):
    value = answers["corrects_claude"]["noul"]
    if value >= YES:
        return "flagged"
    if value <= NO:
        return "clear"
    return "unsettled"


def rule_hit(answers):
    """("missed" or "restated", rule name) when the turn clearly concerns a rule, otherwise None."""
    for kind in ("missed", "restated"):
        if answers[f"{kind}_rule"]["noul"] >= YES:
            return kind, answers["which_rule"]["choice"]
    return None


def triage(turn, key, rules):
    result = {"session": turn["session"], "timestamp": turn["timestamp"], "user_message": turn["user_message"][:300]}
    try:
        response = ask(request_body(turn), key)
        result.update(category=classify(response["answers"]), model=response["model"],
                      corrects_claude=round(response["answers"]["corrects_claude"]["noul"], 3))
        answers = ask(rule_body(turn, rules), key)["answers"]
        hit = rule_hit(answers)
        result.update(missed_rule=round(answers["missed_rule"]["noul"], 3),
                      restated_rule=round(answers["restated_rule"]["noul"], 3),
                      rule_kind=hit and hit[0], rule=hit and hit[1])
    except (urllib.error.URLError, TimeoutError, ValueError) as error:
        return {**result, "category": "error", "error": str(error)}
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cwd", default=os.getcwd(), help="project whose transcripts are read")
    parser.add_argument("--sessions", type=int, default=10, help="most recent sessions to read")
    parser.add_argument("--all", action="store_true", help="also print clear turns")
    parser.add_argument("--rules", action="append", type=Path, help="instruction file whose bullets are the rules (default: harness AGENTS.md and claude/CLAUDE.md)")
    parser.add_argument("--dry-run", action="store_true", help="print request bodies without calling the API")
    args = parser.parse_args()
    rules = load_rules(args.rules or DEFAULT_RULES)

    directory = project_dir(args.cwd)
    paths = sorted(directory.glob("*.jsonl"), key=lambda path: path.stat().st_mtime, reverse=True)[: args.sessions]
    if not paths:
        sys.exit(f"No transcripts in {directory}")
    # Transcripts record the same message more than once, and forks copy earlier history.
    found = list({turn["uuid"]: turn for path in reversed(paths) for turn in turns(path)}.values())

    if args.dry_run:
        for turn in found:
            print(json.dumps(request_body(turn), ensure_ascii=False))
        if found:
            print(json.dumps(rule_body(found[0], rules), ensure_ascii=False), file=sys.stderr)
            print("The line above is the rule request that every turn also sends.", file=sys.stderr)
        print(f"{len(found)} turns from {len(paths)} sessions", file=sys.stderr)
        return

    key = os.environ.get("TYPESAFE_API_KEY")
    if not key:
        sys.exit("TYPESAFE_API_KEY is not set")
    with ThreadPoolExecutor(max_workers=4) as pool:
        results = list(pool.map(lambda turn: triage(turn, key, rules), found))
    for result in results:
        if args.all or result["category"] != "clear" or result.get("rule"):
            print(json.dumps(result, ensure_ascii=False))
    counts = Counter((result["rule_kind"], result["rule"]) for result in results if result.get("rule"))
    for (kind, rule), count in counts.most_common():
        print(f"{count}\t{kind}\t{rule}", file=sys.stderr)
    errors = sum(result["category"] == "error" for result in results)
    print(f"{len(results)} turns, {errors} errors", file=sys.stderr)
    sys.exit(1 if errors else 0)


if __name__ == "__main__":
    main()
