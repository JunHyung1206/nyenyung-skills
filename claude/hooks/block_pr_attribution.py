#!/usr/bin/env python3
"""Block Claude Code attribution in explicitly supplied GitHub PR bodies."""

import json
from pathlib import Path
import re
import shlex
import sys


ATTRIBUTION = re.compile(r"Generated with \[?Claude Code|claude\.com/claude-code", re.IGNORECASE)
PULLS_ENDPOINT = re.compile(r"/?repos/[^/]+/[^/]+/pulls(?:/(\d+))?")
GRAPHQL_PR_MUTATIONS = {"createPullRequest", "updatePullRequest"}
GRAPHQL_TOKENS = re.compile(r'"""(?:\\.|.)*?"""|"(?:\\.|[^"\\])*"|#[^\r\n]*|\$\w+|\w+|[{}():]', re.DOTALL)
SEPARATORS = "();&|\n"
SHELL_COMMENTS = re.compile(r"""'[^']*'|"(?:\\.|[^"\\])*"|\\.|(?<![^\s;|&()])#[^\n]*""")
QUOTED_SUBSTITUTION = re.compile(r'(?:^|[;|&\n])\s*\w+="\$\(([^\n]*)\)"(?=\s*(?:[;|&\n]|$))')
HEREDOC = re.compile(r"""[ \t]+<<-?[ \t]*(['"]?)([A-Za-z_]\w*)\1[ \t]*\n""")
API_OPTIONS = {
    "-X", "--method", "-f", "--raw-field", "-F", "--field", "--input",
    "--cache", "-H", "--header", "--hostname", "-q", "--jq", "-p", "--preview", "-t", "--template",
}
PR_OPTIONS = {
    "-b", "--body", "-F", "--body-file", "-t", "--title", "-B", "--base", "-H", "--head",
    "-a", "--assignee", "-l", "--label", "-m", "--milestone", "-p", "--project", "-r", "--reviewer",
    "--add-assignee", "--remove-assignee", "--add-label", "--remove-label", "--add-project", "--remove-project",
    "--add-reviewer", "--remove-reviewer", "--milestone", "--repo", "-R",
}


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


def without_comments(text):
    return SHELL_COMMENTS.sub(lambda match: "" if match[0].startswith("#") else match[0], text)


def command_bodies(text):
    # Keep data supplied through stdin with the command that owns the heredoc.
    for document in HEREDOC.finditer(text):
        prefix = text[:document.start()]
        executable = without_comments(prefix)
        if executable.rpartition("\n")[2] != prefix.rpartition("\n")[2]:
            continue
        parts = list(commands(executable))
        if not parts:
            continue
        end = re.search(r"^\t*" + document[2] + r"\r?$", text[document.end():], re.MULTILINE)
        if end is None:
            continue
        for part in parts[:-1]:
            yield from bodies(part)
        yield from bodies(parts[-1], stdin=text[document.end():document.end() + end.start()])
        yield from command_bodies(text[document.end() + end.end():])
        return

    text = without_comments(text)
    for part in commands(text):
        yield from bodies(part)
    for substitution in QUOTED_SUBSTITUTION.finditer(text):
        yield from command_bodies(substitution[1])


def arguments(tokens, valued_options):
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


def file_text(name, stdin=""):
    if name == "-":
        return stdin
    try:
        return Path(name).read_text(encoding="utf-8")
    except (OSError, UnicodeError, ValueError):
        return ""


def graphql_bodies(payload):
    query = payload.get("query")
    variables = payload.get("variables", payload)
    if not isinstance(query, str):
        return
    tokens = [token for token in GRAPHQL_TOKENS.findall(query) if not token.startswith("#")]
    for index, token in enumerate(tokens):
        if token not in GRAPHQL_PR_MUTATIONS or tokens[index + 1:index + 4] != ["(", "input", ":"]:
            continue
        if index + 4 >= len(tokens):
            continue
        argument = tokens[index + 4]
        if argument.startswith("$") and isinstance(variables, dict):
            value = variables.get(argument[1:])
            if isinstance(value, dict):
                yield value.get("body")
        if argument != "{":
            continue
        depth = 1
        for field in range(index + 5, len(tokens)):
            name = tokens[field]
            depth += (name == "{") - (name == "}")
            if depth == 0:
                break
            if depth == 1 and name == "body" and tokens[field + 1:field + 2] == [":"] and field + 2 < len(tokens):
                value = tokens[field + 2]
                if value.startswith("$") and isinstance(variables, dict):
                    yield variables.get(value[1:])
                elif value.startswith('"'):
                    yield value


def api_bodies(tokens, stdin):
    words, options = arguments(tokens, API_OPTIONS)
    if not words:
        return
    endpoint = words[0].partition("?")[0]
    pull = PULLS_ENDPOINT.fullmatch(endpoint)
    graphql = endpoint.lstrip("/") == "graphql"
    if pull is None and not graphql:
        return

    method = ""
    input_path = ""
    fields = {}
    for flag, value in options:
        if flag in {"-X", "--method"}:
            method = value.upper()
        elif flag == "--input":
            input_path = value
        elif flag in {"-f", "--raw-field", "-F", "--field"}:
            name, separator, value = value.partition("=")
            if separator:
                fields[name] = (value, flag in {"-F", "--field"} and value.startswith("@"))
    if not method:
        method = "POST" if fields or input_path else "GET"
    if graphql and method != "POST":
        return
    if pull is not None and method != ("PATCH" if pull[1] else "POST"):
        return

    if input_path:
        try:
            payload = json.loads(file_text(input_path, stdin))
        except ValueError:
            return
    else:
        payload = {}
        for name, (value, from_file) in fields.items():
            if graphql or name == "body":
                value = file_text(value[1:], stdin) if from_file else value
                nested = re.fullmatch(r"(\w+)\[(\w+)\]", name) if graphql else None
                if nested:
                    root = payload.setdefault(nested[1], {})
                    if isinstance(root, dict):
                        root[nested[2]] = value
                else:
                    payload[name] = value
    if not isinstance(payload, dict):
        return
    if graphql:
        yield from graphql_bodies(payload)
    else:
        yield payload.get("body")


def bodies(command, stdin=""):
    for index, token in enumerate(command):
        if token in {"if", "then", "elif", "else", "do", "!", "command", "env"} or re.fullmatch(r"\w+=.*", token, re.DOTALL):
            continue
        if Path(token).name != "gh":
            return
        args = command[index + 1:]
        if args[:1] == ["api"]:
            yield from api_bodies(args[1:], stdin)
        elif args[:2] in (["pr", "create"], ["pr", "edit"]):
            _, options = arguments(args[2:], PR_OPTIONS)
            for flag, value in options:
                if flag in {"-b", "--body"}:
                    yield value
                elif flag in {"-F", "--body-file"}:
                    yield file_text(value, stdin)
        return


def main():
    try:
        event = json.load(sys.stdin)
    except json.JSONDecodeError:
        return 0
    tool_input = event.get("tool_input") if isinstance(event, dict) else None
    command = tool_input.get("command") if isinstance(tool_input, dict) else None
    if not isinstance(command, str):
        return 0
    if any(isinstance(body, str) and ATTRIBUTION.search(body) for body in command_bodies(command)):
        print("PR 본문에 'Generated with Claude Code' 문구를 넣지 않는다(사용자 지시). 문구를 빼고 다시 실행한다.", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
