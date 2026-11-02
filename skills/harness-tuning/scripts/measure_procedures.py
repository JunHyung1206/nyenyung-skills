#!/usr/bin/env python3
"""Measure what harness procedures cost in real sessions: subagent runs, hook blocks, and skill reads.

Reads Claude Code transcripts and Codex session logs locally and prints counts only. It sends nothing
anywhere. What each procedure caught (findings fixed, test gaps found) needs reading the reports and is
not measured here.
"""
import argparse
from collections import Counter, defaultdict
from datetime import datetime
import json
import os
from pathlib import Path
import re

SKILL_READ = re.compile(r"skills/([a-z0-9-]+)/SKILL\.md")
SLASH_LOAD = re.compile(r"Base directory for this skill: \S*/skills/([a-z0-9-]+)")  # `/skill-name`로 부른 스킬
EVAL_RUN = "private-var-folders"  # evals/run.py runs in a temporary directory


def records(path):
    with open(path, encoding="utf-8", errors="replace") as lines:
        for line in lines:
            try:
                record = json.loads(line)
            except json.JSONDecodeError:
                continue
            if isinstance(record, dict):
                yield record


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
            for record in records(transcript):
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
        for log in project.glob("*/subagents/*.jsonl"):
            if not recent(log, since):
                continue
            meta = log.with_suffix(".meta.json")
            try:
                kind = json.loads(meta.read_text(encoding="utf-8")).get("agentType") or "?"
            except (OSError, json.JSONDecodeError):
                kind = "?"
            agents[kind]["runs"] += 1
            counted = set()
            for record in records(log):
                message = record.get("message") or {}
                usage = message.get("usage")
                if isinstance(usage, dict) and message.get("id") not in counted:
                    counted.add(message.get("id"))
                    agents[kind]["output"] += usage.get("output_tokens") or 0
                    agents[kind]["context"] += context_tokens(usage)
    return main, agents, blocks, skills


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
            if payload.get("type") not in ("function_call", "custom_tool_call"):
                continue
            for name in SKILL_READ.findall(json.dumps(payload)):
                skills[name].add(log.stem)
    return skills


def main():
    parser = argparse.ArgumentParser(description="measure harness procedure cost from local session logs")
    parser.add_argument("--since", required=True, help="YYYY-MM-DD; only logs modified since then")
    parser.add_argument("--exclude", default="agent-harness",
                        help="skip sessions whose project or cwd contains this, so harness maintenance does not count as use")
    args = parser.parse_args()
    since = datetime.strptime(args.since, "%Y-%m-%d").timestamp()
    claude = Path(os.environ.get("CLAUDE_CONFIG_DIR") or Path.home() / ".claude").expanduser() / "projects"
    codex = Path(os.environ.get("CODEX_HOME") or Path.home() / ".codex").expanduser() / "sessions"

    main_tokens, agents, blocks, claude_skills = measure_claude(claude, since, args.exclude) if claude.is_dir() else (Counter(), {}, Counter(), {})
    codex_skills = measure_codex(codex, since, args.exclude) if codex.is_dir() else {}

    print("## Claude main sessions")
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
