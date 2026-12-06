#!/usr/bin/env python3
"""Block `gh pr create/edit` whose base branch or title breaks the repository rules in git-hooks/repo_rules.py, and
`git commit/push --no-verify` that would skip the git hooks enforcing the same rules."""

import json
import os
from pathlib import Path
import sys

from shell_commands import arguments, git_subcommand, located_commands

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "git-hooks"))
from repo_rules import rules_for_dir, rules_for_slug, title_error  # noqa: E402

PR_OPTIONS = {
    "-t": "title", "--title": "title", "-B": "base", "--base": "base", "-H": "head", "--head": "head",
    "-R": "repo", "--repo": "repo", "-b": None, "--body": None, "-F": None, "--body-file": None,
    "-a": None, "--assignee": None, "-l": None, "--label": None, "-m": None, "--milestone": None,
    "-p": None, "--project": None, "-r": None, "--reviewer": None, "-T": None, "--template": None,
}
# `git commit` short options that take a value; letters after one of them are its value, not more flags.
COMMIT_VALUED_SHORT = set("mFCcSut")


def pr_errors(action, args, cwd):
    _, pairs = arguments(args, PR_OPTIONS)
    found = {PR_OPTIONS[flag]: value for flag, value in pairs if PR_OPTIONS[flag]}
    rules = rules_for_slug(found["repo"]) if "repo" in found else rules_for_dir(cwd)
    # 커밋·브랜치 규칙만 있고 PR 규칙(`pr_base`)이 없는 저장소는 PR을 검사하지 않는다.
    if not rules or "pr_base" not in rules:
        return []
    base = found.get("base")
    release = rules.get("release")
    if release and found.get("head") == release["head"] and base == release["base"]:
        return []
    errors = []
    if (action == "create" or base is not None) and base != rules["pr_base"]:
        errors.append(f"PR 대상 브랜치는 {rules['pr_base']}입니다. `--base {rules['pr_base']}`를 붙이세요 (지금: {base or '지정 안 함'}).")
        if release and base == release["base"]:
            errors.append(f"{release['head']}에서 {release['base']}로 가는 운영 배포 PR이면 `--head {release['head']}`를 붙이세요.")
    title = found.get("title")
    # `$(...)`나 변수로 만든 제목은 실행 전에 알 수 없어 검사하지 않는다.
    if title is not None and "$" not in title:
        error = title_error(rules, title)
        if error:
            errors.append("PR " + error)
    return errors


def skips_commit_hooks(args):
    for arg in args:
        if arg == "--no-verify":
            return True
        if arg.startswith("-") and not arg.startswith("--"):
            for letter in arg[1:]:
                if letter == "n":
                    return True
                if letter in COMMIT_VALUED_SHORT:
                    break
    return False


def git_errors(words, cwd):
    """`git [options] commit|push ... --no-verify` in a rule repository."""
    args, where = git_subcommand(words, cwd)
    if args[:1] == ["commit"]:
        skips = skips_commit_hooks(args[1:])
    elif args[:1] == ["push"]:
        skips = "--no-verify" in args[1:]
    else:
        return []
    if skips and rules_for_dir(where):
        return [f"이 저장소에서는 `git {args[0]} --no-verify`로 커밋·브랜치 규칙 검사를 건너뛸 수 없습니다."]
    return []


def main():
    try:
        event = json.load(sys.stdin)
    except ValueError:
        return 0
    tool_input = event.get("tool_input") if isinstance(event, dict) else None
    command = tool_input.get("command") if isinstance(tool_input, dict) else None
    if not isinstance(command, str):
        return 0
    errors = []
    for words, cwd in located_commands(command, event.get("cwd") or os.getcwd()):
        program = Path(words[0]).name
        if program == "gh" and words[1:2] == ["pr"] and words[2:3] in (["create"], ["edit"]):
            errors += pr_errors(words[2], words[3:], cwd)
        elif program == "git":
            errors += git_errors(words, cwd)
    if errors:
        print("저장소 규칙 위반으로 막았습니다:\n- " + "\n- ".join(errors), file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
