"""Split a Bash command line into simple commands for the PreToolUse hooks."""

import os
from pathlib import Path
import re
import shlex

SEPARATORS = "();&|\n"
PREFIXES = {"if", "then", "elif", "else", "do", "!", "command", "env"}
CD_OPTIONS = {"-L", "-P", "-e", "-@", "--"}
GIT_VALUED_OPTIONS = {"-C", "-c", "--git-dir", "--work-tree", "--namespace", "--exec-path", "--config-env"}
SHELL_COMMENTS = re.compile(r"""'[^']*'|"(?:\\.|[^"\\])*"|\\.|(?<![^\s;|&()])#[^\n]*""")


def without_comments(text):
    """Drop `# ...` comments while keeping quoted strings and escaped characters as they are."""
    return SHELL_COMMENTS.sub(lambda match: "" if match[0].startswith("#") else match[0], text)


def tokens(text):
    """Return shell words and separator runs such as `&&` or `(`, or [] when quoting is unbalanced."""
    lexer = shlex.shlex(text.replace("\\\n", ""), posix=True, punctuation_chars=SEPARATORS)
    lexer.whitespace = " \t\r"
    lexer.whitespace_split = True
    lexer.commenters = ""
    try:
        return list(lexer)
    except ValueError:
        return []


def is_separator(token):
    return bool(token) and all(character in SEPARATORS for character in token)


def commands(text):
    command = []
    for token in tokens(text):
        if is_separator(token):
            if command:
                yield command
            command = []
        else:
            command.append(token)
    if command:
        yield command


def arguments(tokens, valued_options):
    """Split words from `(option, value)` pairs, reading `--opt=value` and attached short values such as `-Bmain`."""
    words = []
    options = []
    remaining = iter(tokens)
    for token in remaining:
        flag, equals, value = token.partition("=")
        if flag not in valued_options and token.startswith("-") and not token.startswith("--"):
            if token[:2] in valued_options and len(token) > 2:
                flag, equals, value = token[:2], "=", token[2:].removeprefix("=")
        if flag in valued_options:
            options.append((flag, value if equals else next(remaining, "")))
        elif not token.startswith("-"):
            words.append(token)
    return words, options


def expand(value):
    return Path(os.path.expandvars(os.path.expanduser(value)))


def located_commands(text, cwd):
    """Yield (words from the program name on, directory it runs in) for each simple command. Leading keywords such as
    `if`, `env` or `!` and `NAME=value` are dropped, `cd` moves the directory, and a subshell `( ... )` keeps its `cd`
    to itself."""
    cwd = Path(cwd)
    outer = []
    command = []
    for token in tokens(without_comments(text)) + [";"]:
        if not is_separator(token):
            command.append(token)
            continue
        words = command
        while words and (words[0] in PREFIXES or ("=" in words[0] and not words[0].startswith("-"))):
            words = words[1:]
        if words[:1] == ["cd"]:
            targets = [arg for arg in words[1:] if arg not in CD_OPTIONS]
            if targets[:1] != ["-"]:
                cwd = cwd / expand(targets[0] if targets else "~")
        elif words:
            yield words, cwd
        command = []
        for character in token:
            if character == "(":
                outer.append(cwd)
            elif character == ")" and outer:
                cwd = outer.pop()


def git_subcommand(words, cwd):
    """For `git [global options] <subcommand> ...`, return (subcommand and its arguments, directory after `-C`)."""
    args = list(words[1:])
    where = Path(cwd)
    while args and args[0].startswith("-"):
        option = args.pop(0)
        if option in GIT_VALUED_OPTIONS and args:
            value = args.pop(0)
            if option == "-C":
                where = where / expand(value)
    return args, where
