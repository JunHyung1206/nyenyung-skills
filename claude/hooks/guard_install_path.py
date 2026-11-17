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

from shell_commands import is_separator, tokens, without_comments

MESSAGE = (
    "설치 경로 {install}는 모든 세션이 쓰는 하네스라 main에 두고 고치지 않는다. "
    "worktree를 만들어(`git -C {install} worktree add -b <브랜치> .claude/worktrees/<이름> main`) 그 안에서 고친다."
)
PREFIXES = {"if", "then", "elif", "else", "do", "!", "command", "env"}
CD_OPTIONS = {"-L", "-P", "-e", "-@", "--"}
GIT_VALUED_OPTIONS = {"-C", "-c", "--git-dir", "--work-tree", "--namespace", "--exec-path", "--config-env"}


def install_path():
    return (Path.home() / "source" / "agent-harness").resolve()


def in_install_checkout(path, install):
    path = path.resolve()
    if not path.is_relative_to(install):
        return False
    return not path.is_relative_to(install / ".claude" / "worktrees")


def expand(value):
    return Path(os.path.expandvars(os.path.expanduser(value)))


def leaves_main(args):
    # `git switch main` and `git checkout main` bring the checkout back; any other checkout or switch
    # moves it to another branch or rewrites working-tree files.
    words = [arg for arg in args if arg not in {"-q", "--quiet"}]
    return words != ["main"]


def run(command, cwd, install):
    """Return (blocked, cwd after the command) for one simple command."""
    for index, token in enumerate(command):
        if token in PREFIXES or ("=" in token and not token.startswith("-")):
            continue
        if token == "cd":
            targets = [arg for arg in command[index + 1:] if arg not in CD_OPTIONS]
            if targets[:1] == ["-"]:
                return False, cwd
            return False, cwd / expand(targets[0] if targets else "~")
        if Path(token).name != "git":
            return False, cwd
        args = command[index + 1:]
        where = cwd
        while args and args[0].startswith("-"):
            option = args.pop(0)
            if option in GIT_VALUED_OPTIONS and args:
                value = args.pop(0)
                if option == "-C":
                    where = where / expand(value)
        if args[:1] in (["checkout"], ["switch"]) and leaves_main(args[1:]):
            return in_install_checkout(where, install), cwd
        return False, cwd
    return False, cwd


def blocks_bash(text, cwd, install):
    # A subshell `( ... )` keeps its `cd` to itself, so the directory before `(` comes back after `)`.
    outer = []
    command = []
    for token in tokens(without_comments(text)) + [";"]:
        if not is_separator(token):
            command.append(token)
            continue
        if command:
            blocked, cwd = run(command, cwd, install)
            if blocked:
                return True
            command = []
        for character in token:
            if character == "(":
                outer.append(cwd)
            elif character == ")" and outer:
                cwd = outer.pop()
    return False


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
