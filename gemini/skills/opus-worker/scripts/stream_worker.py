#!/usr/bin/env python3
"""opus-worker가 `claude -p --output-format stream-json` 출력을 다룬다. Python 3.9 표준 라이브러리만 쓴다.

  stream_worker.py run --label L --model M --session S --cwd D --trace T --report R -- claude ...
      claude를 자식으로 실행하고, 원본 스트림은 trace에 줄마다 기록하고, 표준출력에는 진행 한 줄씩만 낸다.
      끝나면 최종 보고서를 report에 쓴다. TERM·INT·HUP을 받으면 claude를 끝낸 뒤 128+신호 번호로 끝난다.
  stream_worker.py watch <trace 또는 세션 jsonl> [--pid P --status-file F] [--no-thinking]
      기록을 읽기 좋게 보여 준다. --pid가 살아 있고 상태가 running이면 끝날 때까지 따라 읽는다.
"""
import argparse
import json
import os
import signal
import subprocess
import sys
import time

STOP_SIGNALS = (signal.SIGTERM, signal.SIGINT, signal.SIGHUP)
FILE_TOOLS = ("Read", "Edit", "MultiEdit", "Write", "NotebookEdit")


def short(text, limit=100):
    text = " ".join(str(text).split())
    return text if len(text) <= limit else text[:limit - 1] + "…"


def parse(line):
    try:
        event = json.loads(line)
    except ValueError:
        return None
    return event if isinstance(event, dict) else None


def blocks(event):
    content = (event.get("message") or {}).get("content")
    if isinstance(content, str):
        return [{"type": "text", "text": content}]
    return [block for block in content or [] if isinstance(block, dict)]


def content_text(content):
    """tool_result의 content는 문자열이거나 text 블록 목록이다."""
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        return "\n".join(part.get("text", "") for part in content if isinstance(part, dict))
    return ""


def tool_target(name, args, cwd="", limit=80):
    """도구 호출의 핵심 대상(경로·패턴·명령)을 한 줄로 줄인다."""
    if not isinstance(args, dict):
        return ""
    prefix = cwd.rstrip("/") + "/" if cwd else None

    def path(value):
        value = str(value or "")
        return value[len(prefix):] if prefix and value.startswith(prefix) else value

    if name in FILE_TOOLS:
        target = path(args.get("file_path") or args.get("notebook_path"))
    elif name == "Bash":
        target = args.get("command", "")
    elif name == "Grep":
        target = '"{}"'.format(args.get("pattern", ""))
        if args.get("path"):
            target += " " + path(args["path"])
    elif name == "Glob":
        target = args.get("pattern", "")
        if args.get("path"):
            target += " " + path(args["path"])
    elif name in ("Agent", "Task"):
        target = "{}: {}".format(args.get("subagent_type", "general-purpose"), args.get("description", ""))
    elif name == "WebFetch":
        target = args.get("url", "")
    elif name == "WebSearch":
        target = args.get("query", "")
    elif name == "Skill":
        target = args.get("skill", "")
    elif name == "TodoWrite":
        target = "{}개 항목".format(len(args.get("todos") or []))
    else:
        target = next((value for value in args.values() if isinstance(value, str)), "")
    return short(target, limit)


def human(number):
    number = number or 0
    if number >= 1000000:
        return "{:.1f}M".format(number / 1000000)
    if number >= 1000:
        return "{:.1f}k".format(number / 1000)
    return str(number)


def duration(ms):
    seconds = int((ms or 0) / 1000)
    return "{}m{:02d}s".format(seconds // 60, seconds % 60) if seconds >= 60 else "{}s".format(seconds)


def result_summary(result):
    usage = result.get("usage") or {}
    parts = [
        "turns={}".format(result.get("num_turns", "?")),
        "in={}".format(human(usage.get("input_tokens"))),
        "cc={}".format(human(usage.get("cache_creation_input_tokens"))),
        "cr={}".format(human(usage.get("cache_read_input_tokens"))),
        "out={}".format(human(usage.get("output_tokens"))),
        "cost=${:.2f}".format(result.get("total_cost_usd") or 0),
        "duration={}".format(duration(result.get("duration_ms"))),
    ]
    denials = result.get("permission_denials") or []
    if denials:
        parts.append("denials={}".format(len(denials)))
    return " ".join(parts)


class Progress:
    """스트림 이벤트를 받아 진행 한 줄을 내고, 보고서에 쓸 내용을 모은다."""

    def __init__(self, cwd, emit):
        self.cwd = cwd
        self.emit = emit
        self.tools = {}
        self.result = None
        self.last_text = None
        self.raw = []

    def feed(self, line):
        event = parse(line)
        if event is None:
            if line.strip():
                self.raw.append(line if line.endswith("\n") else line + "\n")
            return
        indent = "    ↳ " if event.get("parent_tool_use_id") else "  "
        kind = event.get("type")
        if kind == "assistant":
            for block in blocks(event):
                if block.get("type") == "tool_use":
                    name = block.get("name", "?")
                    target = tool_target(name, block.get("input"), self.cwd)
                    self.tools[block.get("id")] = (name, target)
                    self.emit("{}{} {}".format(indent, name, target).rstrip())
                elif block.get("type") == "text" and not event.get("parent_tool_use_id"):
                    self.last_text = block.get("text")
        elif kind == "user":
            for block in blocks(event):
                if block.get("type") == "tool_result" and block.get("is_error"):
                    name, target = self.tools.get(block.get("tool_use_id"), ("?", ""))
                    denied = "permission" in content_text(block.get("content")).lower()
                    label = "권한 거부" if denied else "오류"
                    self.emit("{}✗ {}: {} {}".format(indent, label, name, target).rstrip())
        elif kind == "result":
            self.result = event

    def finish_line(self, code):
        if self.result is None:
            return "■ 결과 이벤트 없이 종료 (exit {}). 남은 출력은 보고서에 있음".format(code)
        state = "실패" if self.result.get("is_error") else "완료"
        return "■ {} {} {}".format(state, self.result.get("subtype", "?"), result_summary(self.result))

    def report(self):
        """result 텍스트를 보고서로 쓰고, 없으면 마지막 응답 텍스트를 쓴다. JSON이 아닌 출력은 빠짐없이 덧붙인다."""
        body = self.result.get("result") if self.result else None
        if not isinstance(body, str) or not body.strip():
            body = self.last_text
        raw = "".join(self.raw)
        if not body:
            return raw
        text = body if body.endswith("\n") else body + "\n"
        if raw:
            text += "\n---\nJSON이 아닌 출력 원문:\n\n" + raw
        return text


class Stopped(Exception):
    def __init__(self, signum):
        Exception.__init__(self, signum)
        self.signum = signum


def stop_child(child):
    if child.poll() is None:
        child.terminate()
        try:
            child.wait(timeout=5)
        except subprocess.TimeoutExpired:
            child.kill()
            child.wait()


def make_emitter(stream):
    broken = []

    def emit(line):
        if broken:
            return
        try:
            stream.write(line + "\n")
            stream.flush()
        except (BrokenPipeError, OSError):
            broken.append(True)
    return emit


def record(trace, progress, raw):
    trace.write(raw)
    trace.flush()
    progress.feed(raw.decode("utf-8", "replace"))


def run(opts):
    emit = make_emitter(sys.stdout)
    emit("▶ 시작 model={} mode={} session={}".format(opts.model, opts.label, opts.session[:8]))
    holder = {"child": None, "pending": None, "stopping": False}

    def on_signal(signum, frame):
        if holder["stopping"]:
            return
        if holder["child"] is None:
            holder["pending"] = signum
            return
        holder["stopping"] = True
        stop_child(holder["child"])
        raise Stopped(signum)

    for signum in STOP_SIGNALS:
        signal.signal(signum, on_signal)
    progress = Progress(opts.cwd, emit)
    with open(opts.trace, "wb") as trace:
        try:
            child = subprocess.Popen(opts.command, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
            holder["child"] = child
            if holder["pending"] is not None:
                on_signal(holder["pending"], None)
            for raw in iter(child.stdout.readline, b""):
                record(trace, progress, raw)
            code = child.wait()
            holder["stopping"] = True
            code = 128 - code if code < 0 else code
        except Stopped as stopped:
            code = 128 + stopped.signum
            # claude는 이미 끝났으므로, 끝나며 남긴 출력(오류 원문 등)을 EOF까지 마저 읽는다.
            for raw in child.stdout.read().splitlines(True):
                record(trace, progress, raw)
        # 이제부터 오는 신호는 무시해, 보고서를 쓰다 말고 끊기지 않게 한다.
        holder["stopping"] = True
    with open(opts.report, "w", encoding="utf-8") as report:
        report.write(progress.report())
    emit(progress.finish_line(code))
    return code


class Renderer:
    """trace나 Claude Code 세션 기록의 이벤트를 사람이 읽기 좋게 쓴다."""

    def __init__(self, out, color, thinking):
        self.out = out
        self.color = color
        self.thinking = thinking
        self.tools = {}
        self.cwd = ""

    def paint(self, code, text):
        return "\x1b[{}m{}\x1b[0m".format(code, text) if self.color else text

    def write(self, prefix, text, code=None):
        for line in str(text).splitlines() or [""]:
            line = prefix + line
            self.out.write((self.paint(code, line) if code else line) + "\n")
        self.out.flush()

    def render(self, line):
        event = parse(line)
        if event is None:
            if line.strip():
                self.write("", "(원문) " + line.rstrip("\n"), "2")
            return
        sub = bool(event.get("parent_tool_use_id")) or bool(event.get("isSidechain"))
        prefix = self.paint("35", "┆ ") if sub else ""
        kind = event.get("type")
        if kind == "system" and event.get("subtype") == "init":
            self.cwd = event.get("cwd") or ""
            self.write("", "== 세션 {} model={} cwd={}".format(
                event.get("session_id", "?"), event.get("model", "?"), event.get("cwd", "?")), "1")
        elif kind == "assistant":
            for block in blocks(event):
                self.render_assistant(prefix, block)
        elif kind == "user":
            for block in blocks(event):
                self.render_user(prefix, block)
        elif kind == "result":
            state = "실패" if event.get("is_error") else "완료"
            self.write("", "== {} {} {}".format(state, event.get("subtype", "?"), result_summary(event)),
                       "1;31" if event.get("is_error") else "1;32")

    def render_assistant(self, prefix, block):
        kind = block.get("type")
        # 최신 모델은 thinking 원문을 빈 문자열로 보내는 경우가 많아, 빈 블록은 헤더도 내지 않는다.
        if kind == "thinking" and self.thinking and block.get("thinking", "").strip():
            self.write(prefix, "[생각]", "2")
            self.write(prefix + "  ", block.get("thinking", ""), "2")
        elif kind == "tool_use":
            name = block.get("name", "?")
            self.tools[block.get("id")] = name
            target = tool_target(name, block.get("input"), self.cwd, limit=200)
            self.write(prefix, "→ {} {}".format(name, target).rstrip(), "36")
        elif kind == "text" and block.get("text", "").strip():
            self.write(prefix, "[응답]", "1")
            self.write(prefix + "  ", block["text"])

    def render_user(self, prefix, block):
        kind = block.get("type")
        if kind == "tool_result":
            name = self.tools.get(block.get("tool_use_id"), "?")
            lines = [line for line in content_text(block.get("content")).splitlines() if line.strip()]
            summary = short(lines[0], 120) if lines else ""
            if len(lines) > 1:
                summary += " (+{}줄)".format(len(lines) - 1)
            if block.get("is_error"):
                self.write(prefix, "✗ {} {}".format(name, summary).rstrip(), "31")
            else:
                self.write(prefix, "✓ {} {}".format(name, summary).rstrip(), "32")
        elif kind == "text" and block.get("text", "").strip():
            self.write(prefix, "[지시] " + short(block["text"], 300), "33")


def following(pid, status_file):
    if not pid:
        return False
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        pass
    if status_file:
        try:
            with open(status_file, encoding="utf-8") as file:
                return file.read().strip() == "running"
        except OSError:
            return False
    return True


def read_lines(path, pid=None, status_file=None, interval=0.2):
    """파일을 줄 단위로 읽는다. 워커가 실행 중이면 끝날 때까지 새 줄을 기다린다."""
    while not os.path.exists(path):
        if not following(pid, status_file):
            return
        time.sleep(interval)
    with open(path, "rb") as file:
        pending = b""
        while True:
            chunk = file.readline()
            if chunk:
                pending += chunk
                if pending.endswith(b"\n"):
                    yield pending.decode("utf-8", "replace")
                    pending = b""
                continue
            if not following(pid, status_file):
                pending += file.read()
                for line in pending.splitlines(True):
                    yield line.decode("utf-8", "replace")
                return
            time.sleep(interval)


def watch(opts):
    renderer = Renderer(sys.stdout, sys.stdout.isatty(), not opts.no_thinking)
    try:
        for line in read_lines(opts.path, opts.pid, opts.status_file):
            renderer.render(line)
    except BrokenPipeError:
        # `| head`처럼 읽는 쪽이 먼저 닫은 경우다. 종료 때 남은 버퍼를 다시 쓰다 오류를 내지 않게 표준출력을 버린다.
        os.dup2(os.open(os.devnull, os.O_WRONLY), sys.stdout.fileno())
    except KeyboardInterrupt:
        pass  # Ctrl-C로 관전을 그만둔 경우다.
    return 0


def main(argv):
    # `--` 뒤는 claude 명령이라 argparse가 그 옵션을 해석하지 않게 미리 떼어 둔다.
    command = []
    if "--" in argv:
        argv, command = argv[:argv.index("--")], argv[argv.index("--") + 1:]
    parser = argparse.ArgumentParser(prog="stream_worker.py")
    actions = parser.add_subparsers(dest="action", required=True)
    run_parser = actions.add_parser("run")
    for option in ("--label", "--model", "--session", "--cwd", "--trace", "--report"):
        run_parser.add_argument(option, required=True)
    watch_parser = actions.add_parser("watch")
    watch_parser.add_argument("path")
    watch_parser.add_argument("--pid", type=int)
    watch_parser.add_argument("--status-file")
    watch_parser.add_argument("--no-thinking", action="store_true")
    opts = parser.parse_args(argv)
    if opts.action == "run":
        if not command:
            parser.error("run에는 `--` 뒤에 실행할 명령이 필요함")
        opts.command = command
        return run(opts)
    return watch(opts)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
