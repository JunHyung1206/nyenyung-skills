#!/usr/bin/env python3
"""Keep the harness install checkout on main: block file edits there and branch changes away from main.

Every session runs the hooks and skills linked from this checkout, so an edit or a branch switch there
changes the harness under all of them, and one session's cleanup can wipe another session's edits.
Work happens in a worktree instead. Worktrees under the checkout's .claude/worktrees are allowed.
"""

import json
import os
from pathlib import Path
import shlex
import sys

SEPARATORS = "();&|\n"
MESSAGE = (
    "설치 경로 {install}는 모든 세션이 쓰는 하네스라 main에 두고 고치지 않는다. "
    "worktree를 만들어(`git worktree add -b <브랜치> .claude/worktrees/<이름> main`) 그 안에서 고친다."
)


def install_path():
    return (Path.home() / "source" / "agent-harness").resolve()


def in_install_checkout(path, install):
    path = path.resolve()
    if not path.is_relative_to(install):
        return False
    return not path.is_relative_to(install / ".claude" / "worktrees")


def commands(text):
    lexer = shlex.shlex(text.replace("\\\n", ""), posix=True, punctuation_chars=SEPARATORS)
    lexer.whitespace = " \t\r"
    lexer.whitespace_split = True
    lexer.commenters = ""
    try:
        tokens = list(lexer)
    except ValueError:
        return
    command = []
    for token in tokens:
        if token and all(character in SEPARATORS for character in token):
            if command:
                yield command
            command = []
        else:
            command.append(token)
    if command:
        yield command


def directory(base, value):
    return base / Path(os.path.expanduser(value))


def leaves_main(args):
    # `git switch main` and `git checkout main` bring the checkout back; any other checkout or switch
    # moves it to another branch or rewrites working-tree files.
    words = [arg for arg in args if arg not in {"-q", "--quiet"}]
    return words != ["main"]


def changes_branch(command, cwd, install):
    for index, token in enumerate(command):
        if token in {"if", "then", "elif", "else", "do", "!", "command", "env"} or ("=" in token and not token.startswith("-")):
            continue
        if token == "cd":
            target = command[index + 1] if index + 1 < len(command) else "~"
            return False, directory(cwd, target)
        if Path(token).name != "git":
            return False, cwd
        args = command[index + 1:]
        where = cwd
        while args[:1] in (["-C"], ["-c"]):
            if args[0] == "-C" and len(args) > 1:
                where = directory(where, args[1])
            args = args[2:]
        if args[:1] in (["checkout"], ["switch"]) and leaves_main(args[1:]):
            return in_install_checkout(where, install), cwd
        return False, cwd
    return False, cwd


def main():
    try:
        event = json.load(sys.stdin)
    except json.JSONDecodeError:
        return 0
    tool_input = event.get("tool_input") if isinstance(event, dict) else None
    if not isinstance(tool_input, dict):
        return 0
    install = install_path()
    blocked = False
    target = tool_input.get("file_path") or tool_input.get("notebook_path")
    command = tool_input.get("command")
    if isinstance(target, str):
        blocked = in_install_checkout(Path(os.path.expanduser(target)), install)
    elif isinstance(command, str):
        cwd = Path(event.get("cwd") or os.getcwd())
        for part in commands(command):
            blocked, cwd = changes_branch(part, cwd, install)
            if blocked:
                break
    if blocked:
        print(MESSAGE.format(install=install), file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
