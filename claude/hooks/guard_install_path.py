#!/usr/bin/env python3
"""Keep the harness install checkout on main: block file edits there and branch changes away from main.

Every session runs the hooks and skills linked from this checkout, so an edit or a branch switch there
changes the harness under all of them, and one session's cleanup can wipe another session's edits.
Work happens in a worktree instead. Worktrees under the checkout's .claude/worktrees are allowed.
"""

import json
import os
from pathlib import Path
import sys

from shell_commands import expand, git_subcommand, located_commands

MESSAGE = (
    "설치 경로 {install}는 모든 세션이 쓰는 하네스라 main에 두고 고치지 않는다. "
    "worktree를 만들어(`git -C {install} worktree add -b <브랜치> .claude/worktrees/<이름> main`) 그 안에서 고친다."
)


def install_path():
    return (Path.home() / "source" / "agent-harness").resolve()


def in_install_checkout(path, install):
    path = path.resolve()
    if not path.is_relative_to(install):
        return False
    return not path.is_relative_to(install / ".claude" / "worktrees")


def leaves_main(args):
    # `git switch main` and `git checkout main` bring the checkout back; any other checkout or switch
    # moves it to another branch or rewrites working-tree files.
    words = [arg for arg in args if arg not in {"-q", "--quiet"}]
    return words != ["main"]


def blocks_git(words, cwd, install):
    if Path(words[0]).name != "git":
        return False
    args, where = git_subcommand(words, cwd)
    return args[:1] in (["checkout"], ["switch"]) and leaves_main(args[1:]) and in_install_checkout(where, install)


def blocks_bash(text, cwd, install):
    return any(blocks_git(words, where, install) for words, where in located_commands(text, cwd))


def main():
    try:
        event = json.load(sys.stdin)
    except json.JSONDecodeError:
        return 0
    tool_input = event.get("tool_input") if isinstance(event, dict) else None
    if not isinstance(tool_input, dict):
        return 0
    install = install_path()
    target = tool_input.get("file_path") or tool_input.get("notebook_path")
    command = tool_input.get("command")
    if isinstance(target, str):
        blocked = in_install_checkout(expand(target), install)
    elif isinstance(command, str):
        blocked = blocks_bash(command, Path(event.get("cwd") or os.getcwd()), install)
    else:
        blocked = False
    if blocked:
        print(MESSAGE.format(install=install), file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
