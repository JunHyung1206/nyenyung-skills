"""Split a Bash command line into simple commands for the PreToolUse hooks."""

import shlex

SEPARATORS = "();&|\n"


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
