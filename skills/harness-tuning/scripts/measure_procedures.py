#!/usr/bin/env python3
"""Measure what harness procedures cost in real sessions: session length, user control, subagent runs, hook blocks, and skill reads.

Reads Claude Code transcripts and Codex session logs locally and prints counts only. It sends nothing
anywhere. It counts by when each record was written, not by when its file was last modified: a long
session's file is modified today but still holds last month's calls. What each procedure caught (findings fixed, test gaps found) needs reading the reports and is
not measured here.
"""
import argparse
from collections import Counter, defaultdict
from datetime import datetime
import json
import os
from pathlib import Path
import re
from statistics import median

SKILL_READ = re.compile(r"skills/([a-z0-9-]+)/SKILL\.md")
SLASH_LOAD = re.compile(r"Base directory for this skill: \S*/skills/([a-z0-9-]+)")  # `/skill-name`로 부른 스킬
EVAL_RUN = "private-var-folders"  # evals/run.py runs in a temporary directory
NOT_CODE = (".md", ".txt", ".json", ".yml", ".yaml", ".toml")
NOT_TYPED = ("[Request interrupted", "[Image", "Base directory for this skill")
REMINDER = re.compile(r"<system-reminder>.*?</system-reminder>", re.DOTALL)


def records(path, since=None):
    """The records in a log; with `since`, only those written at or after it. A record without a timestamp is kept."""
    with open(path, encoding="utf-8", errors="replace") as lines:
        for line in lines:
            try:
                record = json.loads(line)
            except json.JSONDecodeError:
                continue
            if isinstance(record, dict) and (since is None or not written_before(record, since)):
                yield record


def written_before(record, since):
    stamp = record.get("timestamp")
    try:
        return datetime.fromisoformat(stamp.replace("Z", "+00:00")).timestamp() < since
    except (AttributeError, ValueError):
        return False


def context_tokens(usage):
    return sum(usage.get(key) or 0 for key in ("input_tokens", "cache_read_input_tokens", "cache_creation_input_tokens"))


def recent(path, since):
    return path.stat().st_mtime >= since


def claude_projects(root, exclude):
    for project in sorted(root.iterdir()):
        if project.is_dir() and EVAL_RUN not in project.name and not (exclude and exclude in project.name):
            yield project


def measure_claude(root, since, exclude):
    main = Counter()
    seen = set()
    agents = defaultdict(Counter)
    blocks = Counter()
    skills = defaultdict(set)
    for project in claude_projects(root, exclude):
        for transcript in project.glob("*.jsonl"):
            if not recent(transcript, since):
                continue
            for record in records(transcript, since):
                message = record.get("message") or {}
                usage = message.get("usage")
                # 한 응답을 content block마다 나눈 레코드와 fork·resume 사본이 같은 usage를 다시 담으므로 message.id마다 한 번만 센다.
                if isinstance(usage, dict) and message.get("id") not in seen:
                    seen.add(message.get("id"))
                    main["output"] += usage.get("output_tokens") or 0
                    main["context"] += context_tokens(usage)
                attachment = record.get("attachment") or {}
                if attachment.get("type") == "hook_blocking_error":
                    error = attachment.get("blockingError") or {}
                    blocks[str(error.get("command") or attachment.get("hookName") or "?")] += 1
                content = message.get("content")
                if record.get("type") == "user":
                    for name in SLASH_LOAD.findall(json.dumps(content)):
                        skills[name].add(transcript.stem)
                if record.get("type") != "assistant" or not isinstance(content, list):
                    continue
                for block in content:
                    if not isinstance(block, dict) or block.get("type") != "tool_use":
                        continue
                    tool_input = block.get("input") or {}
                    if block.get("name") == "Skill" and tool_input.get("skill"):
                        skills[tool_input["skill"]].add(transcript.stem)
                    for name in SKILL_READ.findall(json.dumps(tool_input)):
                        skills[name].add(transcript.stem)
    # fork·resume한 세션에는 서브에이전트 로그가 같은 파일 이름으로, meta 없이 복사된다. worktree에서 이어 가면 다른 프로젝트 폴더에 남는다.
    # 종류는 같은 이름의 meta에서 찾고, 호출과 실행은 이름마다 한 번만 센다.
    kinds = {}
    for project in claude_projects(root, exclude):
        for meta in project.glob("*/subagents/*.meta.json"):
            try:
                kind = json.loads(meta.read_text(encoding="utf-8")).get("agentType")
            except (OSError, json.JSONDecodeError):
                continue
            if kind:
                kinds[meta.name.removesuffix(".meta.json")] = kind
    counted = defaultdict(set)
    for project in claude_projects(root, exclude):
        for log in project.glob("*/subagents/*.jsonl"):
            if not recent(log, since):
                continue
            kind = kinds.get(log.stem, "?")
            for record in records(log, since):
                message = record.get("message") or {}
                usage = message.get("usage")
                if isinstance(usage, dict) and message.get("id") not in counted[log.stem]:
                    # 기간 안에 호출이 하나도 없는 로그는 실행으로 세지 않는다.
                    agents[kind]["runs"] += not counted[log.stem]
                    counted[log.stem].add(message.get("id"))
                    agents[kind]["output"] += usage.get("output_tokens") or 0
                    agents[kind]["context"] += context_tokens(usage)
    return main, agents, blocks, skills


def typed_text(record):
    """The text of a message the user typed, or "" for tool results, summaries, and harness-made turns."""
    if record.get("type") != "user" or record.get("isMeta") or record.get("isSidechain") or record.get("isCompactSummary"):
        return ""
    origin = (record.get("origin") or {}).get("kind")
    if origin not in (None, "human"):
        return ""
    content = (record.get("message") or {}).get("content")
    if isinstance(content, list):
        parts = [part for part in content if isinstance(part, dict)]
        if any(part.get("type") == "tool_result" for part in parts):
            return ""
        content = "\n".join(part.get("text", "") for part in parts if part.get("type") == "text")
    text = REMINDER.sub("", content if isinstance(content, str) else "").strip()
    # origin이 없는 레코드에서 `<`로 시작하는 것은 하네스가 만든 것이다. 사람이 보낸 메시지는 앱이 붙여넣기 태그를 앞에 붙일 수 있다.
    return "" if text.startswith(NOT_TYPED) or (origin is None and text.startswith("<")) else text


def sent_mid_turn(record):
    """True for a message the user sent while Claude was working; it is logged as an attachment, not a user record."""
    attachment = record.get("attachment") or {}
    return (record.get("type") == "attachment" and attachment.get("type") == "queued_command"
            and (attachment.get("origin") or {}).get("kind") == "human")


def measure_sessions(root, since, exclude):
    """One row per main session: how large its context grew and how the user steered it."""
    sessions = []
    seen = set()
    for project in claude_projects(root, exclude):
        # fork가 복사한 앞부분은 이름순으로 먼저 읽힌 세션 쪽에만 센다.
        for transcript in sorted(project.glob("*.jsonl")):
            if not recent(transcript, since):
                continue
            row = {"contexts": [], "turn_calls": [], "compactions": [], "agents": Counter(),
                   "interrupts": 0, "denials": 0, "questions": 0, "code_edits": 0, "began_earlier": False}
            calls = 0
            for record in records(transcript):
                if record.get("isSidechain"):
                    continue
                if written_before(record, since):
                    # 기간 전에 시작한 세션은 기간 안의 첫 호출이 세션의 첫 호출이 아니다.
                    row["began_earlier"] = True
                    continue
                # fork·resume 사본은 앞부분 레코드를 같은 uuid로 다시 담으므로 처음 본 레코드만 센다.
                fresh = record.get("uuid") not in seen
                if record.get("uuid"):
                    seen.add(record["uuid"])
                compact = record.get("compactMetadata")
                if isinstance(compact, dict) and fresh:
                    row["compactions"].append((compact.get("trigger") or "?", compact.get("preTokens") or 0))
                message = record.get("message") or {}
                content = message.get("content")
                if record.get("type") == "user" and fresh:
                    raw = json.dumps(content, ensure_ascii=False)
                    row["interrupts"] += "[Request interrupted by user" in raw
                    row["denials"] += "doesn't want to proceed with this tool use" in raw
                if fresh and (typed_text(record) or sent_mid_turn(record)):
                    row["turn_calls"].append(calls)
                    calls = 0
                if record.get("type") != "assistant":
                    continue
                usage = message.get("usage")
                # 한 응답을 content block마다 나눈 레코드와 fork·resume 사본이 같은 usage를 다시 담으므로 message.id마다 한 번만 센다.
                if isinstance(usage, dict) and context_tokens(usage) and message.get("id") not in seen:
                    seen.add(message.get("id"))
                    row["contexts"].append(context_tokens(usage))
                    calls += 1
                for block in content if isinstance(content, list) else ():
                    if not isinstance(block, dict) or block.get("type") != "tool_use":
                        continue
                    if block.get("id"):
                        if block["id"] in seen:
                            continue
                        seen.add(block["id"])
                    tool_input = block.get("input") or {}
                    name = block.get("name")
                    row["questions"] += name == "AskUserQuestion"
                    if name in ("Agent", "Task"):
                        row["agents"][tool_input.get("subagent_type") or "default"] += 1
                    path = str(tool_input.get("file_path") or "")
                    row["code_edits"] += name in ("Edit", "Write", "MultiEdit") and bool(path) and not path.endswith(NOT_CODE)
            # 첫 사용자 메시지 앞에는 호출이 없으므로 그 자리를 버리고, 마지막 턴의 호출을 더한다.
            row["turn_calls"] = [count for count in row["turn_calls"][1:] + [calls] if count]
            if row["contexts"]:
                sessions.append(row)
    return sessions


def share(part, whole):
    return "{:.0f}%".format(100 * part / whole) if whole else "-"


def print_sessions(sessions):
    contexts = [tokens for row in sessions for tokens in row["contexts"]]
    total = sum(contexts)
    print("## Session length ({} main sessions, {:,} calls)".format(len(sessions), len(contexts)))
    if not sessions:
        return
    firsts = [row["contexts"][0] for row in sessions if not row["began_earlier"]]
    if firsts:
        print("context at first call: median {:,}".format(int(median(firsts))))
    print("largest context in a session: median {:,}; sessions over 300k: {}".format(
        int(median(max(row["contexts"]) for row in sessions)), sum(max(row["contexts"]) > 300_000 for row in sessions)))
    for line in (200_000, 300_000):
        print("context tokens re-read above {}k: {}".format(line // 1000, share(sum(max(0, tokens - line) for tokens in contexts), total)))
    compactions = [item for row in sessions for item in row["compactions"]]
    for trigger in sorted({trigger for trigger, _ in compactions}):
        sizes = [size for kind, size in compactions if kind == trigger]
        print("compactions ({}): {}, median size before {:,}".format(trigger, len(sizes), int(median(sizes))))

    turns = sorted(count for row in sessions for count in row["turn_calls"])
    print("\n## Control")
    if turns:
        long_turns = [count for count in turns if count > 100]
        print("calls per user message: median {}, p90 {}, max {}".format(int(median(turns)), turns[int(len(turns) * 0.9)], turns[-1]))
        print("user messages followed by over 100 calls: {} of {} ({} of calls)".format(len(long_turns), len(turns), share(sum(long_turns), sum(turns))))
    print("interrupts {}, denied tool calls {}, questions asked {}".format(
        *(sum(row[key] for row in sessions) for key in ("interrupts", "denials", "questions"))))
    edited = [row for row in sessions if row["code_edits"]]
    print("sessions that edited code: {}; with work-reviewer {}, code-reviewer {}, distiller {}".format(
        len(edited), *(sum(bool(row["agents"][kind]) for row in edited) for kind in ("work-reviewer", "code-reviewer", "distiller"))))


def measure_codex(root, since, exclude):
    skills = defaultdict(set)
    for log in root.rglob("*.jsonl"):
        if not recent(log, since):
            continue
        rows = list(records(log))
        cwd = str(((rows[0] if rows else {}).get("payload") or {}).get("cwd") or "")
        if exclude and exclude in cwd:
            continue
        for row in rows:
            payload = row.get("payload") or {}
            if payload.get("type") not in ("function_call", "custom_tool_call") or written_before(row, since):
                continue
            for name in SKILL_READ.findall(json.dumps(payload)):
                skills[name].add(log.stem)
    return skills


def main():
    parser = argparse.ArgumentParser(description="measure harness procedure cost from local session logs")
    parser.add_argument("--since", required=True, help="YYYY-MM-DD (local time); only calls made since then")
    parser.add_argument("--exclude", default="agent-harness",
                        help="skip sessions whose project or cwd contains this, so harness maintenance does not count as use")
    args = parser.parse_args()
    since = datetime.strptime(args.since, "%Y-%m-%d").timestamp()
    claude = Path(os.environ.get("CLAUDE_CONFIG_DIR") or Path.home() / ".claude").expanduser() / "projects"
    codex = Path(os.environ.get("CODEX_HOME") or Path.home() / ".codex").expanduser() / "sessions"

    main_tokens, agents, blocks, claude_skills = measure_claude(claude, since, args.exclude) if claude.is_dir() else (Counter(), {}, Counter(), {})
    codex_skills = measure_codex(codex, since, args.exclude) if codex.is_dir() else {}

    print_sessions(measure_sessions(claude, since, args.exclude) if claude.is_dir() else [])
    print("\n## Claude main sessions")
    print("output {output:,} / context {context:,} tokens".format(**{"output": 0, "context": 0, **main_tokens}))
    print("\n## Claude subagents (runs, output, context tokens)")
    for kind, count in sorted(agents.items(), key=lambda item: -item[1]["output"]):
        print("{}: {} runs, {:,} out, {:,} ctx".format(kind, count["runs"], count["output"], count["context"]))
    print("\n## Hook blocks (by command)")
    for command, count in blocks.most_common():
        print("{}: {}".format(count, command))
    print("\n## Skill reads (sessions: Claude / Codex)")
    # 한 번도 읽지 않은 저장소 스킬도 0으로 보여야 지울 후보가 드러난다.
    harness_skills = {path.parent.name for path in Path(__file__).resolve().parents[2].glob("*/SKILL.md")}
    for name in sorted(harness_skills | set(claude_skills) | set(codex_skills)):
        print("{}: {} / {}".format(name, len(claude_skills.get(name, ())), len(codex_skills.get(name, ()))))


if __name__ == "__main__":
    main()
