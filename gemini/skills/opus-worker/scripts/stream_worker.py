#!/usr/bin/env python3
"""opus-worker가 `claude -p --input-format stream-json --output-format stream-json`을 다룬다. Python 3.9 표준 라이브러리만 쓴다.

  stream_worker.py run --label L --model M --session S --cwd D --trace T --report R --limit-file F
                       --inbox I --stop-file P -- claude ...  < 프롬프트
      claude를 자식으로 실행하고, 표준입력으로 받은 프롬프트를 claude의 stdin에 첫 메시지로 넣는다.
      원본 스트림은 trace에 줄마다 기록하고, 표준출력에는 진행 한 줄씩만 낸다.
      실행 중 inbox 폴더에 들어온 파일은 추가 지시로 넣는다. claude는 stdin이 닫혀야 끝나므로, 턴이 끝났을 때
      inbox를 치워 새 지시를 막고 남은 지시가 없으면 stdin을 닫는다. stop-file이 생기면 중단(interrupt)을 요청한다.
      끝나면 최종 보고서를 report에 쓴다. 사용·지출 한도로 실패했으면 리셋 안내를 limit-file에 남긴다.
      TERM·INT·HUP을 받으면 claude를 끝낸 뒤 128+신호 번호로 끝난다.
  stream_worker.py watch <trace 또는 세션 jsonl> [--alive-file A --status-file F] [--no-thinking]
      기록을 읽기 좋게 보여 준다. 워커가 살아 있고(alive-file의 잠금을 쥠) 상태가 running이면 끝날 때까지 따라 읽는다.
"""
import argparse
import fcntl
import json
import os
import re
import select
import signal
import subprocess
import sys
import time
import uuid

STOP_SIGNALS = (signal.SIGTERM, signal.SIGINT, signal.SIGHUP)
# 중단을 요청한 뒤 이만큼 기다려도 턴이 끝나지 않으면 stdin을 닫는다. 그래도 남으면 worker stop이 TERM을 보낸다.
INTERRUPT_GRACE = 5
# 구독 한도 창. rate_limit_event의 unifiedWindows 키와 요약 줄에 쓸 이름이다.
RATE_WINDOWS = (("five_hour", "5h"), ("seven_day", "7d"))
FILE_TOOLS = ("Read", "Edit", "MultiEdit", "Write", "NotebookEdit")
CONTEXT_KEYS = ("input_tokens", "cache_creation_input_tokens", "cache_read_input_tokens")
# Claude 구독의 사용·지출 한도 안내. 컨텍스트 한도나 API rate limit 같은 다른 한도는 넣지 않는다.
LIMIT = re.compile(r"\b(?:usage|spend|spending|5-hour|weekly|session) limit\b", re.IGNORECASE)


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


def context_tokens(event):
    """메인 세션의 assistant 이벤트가 한 번에 실은 컨텍스트 크기. 서브에이전트 이벤트는 0으로 친다."""
    if event.get("type") != "assistant" or event.get("parent_tool_use_id") or event.get("isSidechain"):
        return 0
    usage = (event.get("message") or {}).get("usage")
    if not isinstance(usage, dict):
        return 0
    return sum(usage.get(key) or 0 for key in CONTEXT_KEYS)


def limit_notice(text):
    """한도 문구가 있으면 그 줄의 리셋 안내(없으면 빈 문자열)를, 한도 문구가 없으면 None을 돌려준다."""
    for line in text.splitlines():
        if LIMIT.search(line):
            parts = (part.strip() for part in re.split(r"[·∙|]", line))
            return next((short(part, 120) for part in parts if "reset" in part.lower()), "")
    return None


class RateLimits:
    """rate_limit_event에서 한도 창별 사용률의 처음 값과 마지막 값을 모은다."""

    def __init__(self):
        self.seen = {}

    def feed(self, event):
        if event.get("type") != "rate_limit_event":
            return
        windows = (event.get("rate_limit_info") or {}).get("unifiedWindows") or {}
        for key, label in RATE_WINDOWS:
            value = (windows.get(key) or {}).get("utilization")
            if isinstance(value, (int, float)) and not isinstance(value, bool):
                self.seen.setdefault(label, [round(value * 100)] * 2)[1] = round(value * 100)

    def summary(self):
        parts = []
        for _, label in RATE_WINDOWS:
            if label in self.seen:
                first, last = self.seen[label]
                parts.append("{}={}%".format(label, first) if first == last else "{}={}%→{}%".format(label, first, last))
        return " ".join(parts)


def result_summary(result, peak=0, limits=""):
    usage = result.get("usage") or {}
    parts = [
        "turns={}".format(result.get("num_turns", "?")),
        "in={}".format(human(usage.get("input_tokens"))),
        "cc={}".format(human(usage.get("cache_creation_input_tokens"))),
        "cr={}".format(human(usage.get("cache_read_input_tokens"))),
        "out={}".format(human(usage.get("output_tokens"))),
        "peak={}".format(human(peak)) if peak else "",
        "cost=${:.2f}".format(result.get("total_cost_usd") or 0),
        "duration={}".format(duration(result.get("duration_ms"))),
    ]
    denials = result.get("permission_denials") or []
    if denials:
        parts.append("denials={}".format(len(denials)))
    parts.append(limits)
    return " ".join(part for part in parts if part)


class Progress:
    """스트림 이벤트를 받아 진행 한 줄을 내고, 보고서에 쓸 내용을 모은다."""

    def __init__(self, cwd, emit, prompt_uuid=None):
        self.cwd = cwd
        self.emit = emit
        self.prompt_uuid = prompt_uuid
        self.tools = {}
        self.results = []
        self.last_text = None
        self.raw = []
        self.undelivered = []
        # stdin에 썼지만 claude가 아직 읽었다고 알리지 않은 추가 지시(uuid → 원문). 읽기 전에 claude가 끝나면 전달되지 않은 것이다.
        self.awaiting = {}
        self.peak = 0
        self.stopping = False
        self.limits = RateLimits()

    @property
    def result(self):
        """마지막 result. 비용·토큰은 프로세스 누적값이라 요약과 판정은 이 값을 본다."""
        return self.results[-1] if self.results else None

    def feed(self, line):
        """이벤트 하나를 처리하고 그 type을 돌려준다. JSON이 아닌 줄은 None을 돌려준다."""
        event = parse(line)
        if event is None:
            if line.strip():
                self.raw.append(line if line.endswith("\n") else line + "\n")
            return None
        indent = "    ↳ " if event.get("parent_tool_use_id") else "  "
        kind = event.get("type")
        self.peak = max(self.peak, context_tokens(event))
        self.limits.feed(event)
        if kind == "user" and event.get("isReplay"):
            # stdin으로 넣은 메시지를 claude가 읽은 시점이다. 첫 프롬프트는 진행 줄에 내지 않는다.
            self.awaiting.pop(event.get("uuid"), None)
            if event.get("uuid") != self.prompt_uuid:
                text = content_text((event.get("message") or {}).get("content"))
                self.emit("  ✉ 추가 지시 전달: {}".format(short(text, 80)))
        elif kind == "assistant":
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
                    text = content_text(block.get("content")).lower()
                    # worker stop의 중단 요청으로 끊긴 도구는 권한 문제가 아니다.
                    if self.stopping:
                        label = "중단"
                    else:
                        label = "권한 거부" if "permission" in text else "오류"
                    self.emit("{}✗ {}: {} {}".format(indent, label, name, target).rstrip())
        elif kind == "result":
            self.results.append(event)
        return kind

    def lost(self, texts):
        """넣지 못한 추가 지시를 진행 줄과 보고서에 남긴다."""
        for text in texts:
            self.emit("  ✉ 전달하지 못한 추가 지시: {}".format(short(text, 80)))
        self.undelivered.extend(texts)

    def finish_line(self, code):
        if self.result is None:
            return "■ 결과 이벤트 없이 종료 (exit {}). 남은 출력은 보고서에 있음".format(code)
        state = "실패" if self.result.get("is_error") else "완료"
        summary = result_summary(self.result, self.peak, self.limits.summary())
        return "■ {} {} {}".format(state, self.result.get("subtype", "?"), summary)

    def limit_notice(self, code):
        """사용·지출 한도로 실패했는지 result 텍스트와 JSON이 아닌 출력에서 가려낸다. 정상으로 끝난 회차는 보지 않는다."""
        failed = code != 0 or self.result is None or bool(self.result.get("is_error"))
        if not failed:
            return None
        body = self.result.get("result") if self.result else None
        return limit_notice((body if isinstance(body, str) else "") + "\n" + "".join(self.raw))

    def report(self):
        """result 텍스트를 나온 순서대로 보고서로 쓰고, 없으면 마지막 응답 텍스트를 쓴다.
        JSON이 아닌 출력과 넣지 못한 추가 지시는 빠짐없이 덧붙인다."""
        bodies = [result.get("result") for result in self.results]
        bodies = [body if body.endswith("\n") else body + "\n" for body in bodies if isinstance(body, str) and body.strip()]
        body = "\n---\n\n".join(bodies) or self.last_text
        raw = "".join(self.raw)
        text = ""
        if body:
            text = body if body.endswith("\n") else body + "\n"
        if raw:
            text = text + "\n---\nJSON이 아닌 출력 원문:\n\n" + raw if text else raw
        if self.undelivered:
            text += "\n---\n전달하지 못한 추가 지시:\n\n" + "\n\n".join(self.undelivered) + "\n"
        return text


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
    return progress.feed(raw.decode("utf-8", "replace"))


def user_message(text, message_id):
    return {"type": "user", "uuid": message_id, "message": {"role": "user", "content": text}}


class Channel:
    """claude의 stdin. 이미 끝난 claude에 쓰면 닫힌 것으로 치고 False를 돌려준다."""

    def __init__(self, stream):
        self.stream = stream
        self.open = True

    def send(self, event):
        if not self.open:
            return False
        try:
            self.stream.write((json.dumps(event, ensure_ascii=False) + "\n").encode("utf-8"))
            self.stream.flush()
            return True
        except OSError:
            self.close()
            return False

    def close(self):
        if self.open:
            self.open = False
            try:
                self.stream.close()
            except OSError:
                pass


class Inbox:
    """worker send가 추가 지시 파일을 옮겨 넣는 폴더. send는 폴더가 없으면 실패한다.
    봉인(seal)은 폴더를 다른 이름으로 바꿔 새 지시를 막고 이미 들어온 지시를 꺼낸다.
    이름 바꾸기와 send의 옮기기가 모두 원자적이라, 성공한 send의 지시는 꺼내지거나 send가 실패한다."""

    def __init__(self, path):
        self.path = path
        self.sealed = path + ".sealed"

    @staticmethod
    def drain(folder):
        texts = []
        try:
            names = sorted(os.listdir(folder))
        except FileNotFoundError:
            return texts
        for name in names:
            path = os.path.join(folder, name)
            with open(path, encoding="utf-8", errors="replace") as file:
                texts.append(file.read())
            os.remove(path)
        return texts

    def take(self):
        return self.drain(self.path)

    def seal(self):
        try:
            os.rename(self.path, self.sealed)
        except FileNotFoundError:
            pass  # 이미 봉인됐다. 봉인과 겹쳐 들어온 지시가 남아 있을 수 있어 아래에서 마저 꺼낸다.
        return self.drain(self.sealed)

    def reopen(self):
        os.rename(self.sealed, self.path)

    def remove(self):
        try:
            os.rmdir(self.sealed)
        except OSError:
            pass


def run(opts):
    emit = make_emitter(sys.stdout)
    emit("▶ 시작 model={} mode={} session={}".format(opts.model, opts.label, opts.session[:8]))
    # bash의 here-string이 끝에 붙인 줄바꿈 하나만 뗀다.
    prompt = sys.stdin.buffer.read().decode("utf-8", "replace")
    prompt = prompt[:-1] if prompt.endswith("\n") else prompt
    # 신호는 표시만 하고 아래 루프가 처리한다. 루프가 select로 짧게 깨어나므로 곧 반영된다.
    signals = []
    for signum in STOP_SIGNALS:
        signal.signal(signum, lambda signum, frame: signals.append(signum))
    prompt_uuid = str(uuid.uuid4())
    progress = Progress(opts.cwd, emit, prompt_uuid)
    inbox = Inbox(opts.inbox)
    with open(opts.trace, "wb") as trace:
        child = subprocess.Popen(
            opts.command, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
        )
        channel = Channel(child.stdin)
        channel.send(user_message(prompt, prompt_uuid))
        stopped_by = None
        interrupted_at = None

        def deliver(texts):
            for text in texts:
                message_id = str(uuid.uuid4())
                if channel.send(user_message(text, message_id)):
                    progress.awaiting[message_id] = text
                else:
                    progress.lost([text])

        def stop_requested():
            return interrupted_at is not None or os.path.exists(opts.stop_file)

        def on_result():
            # claude는 턴이 끝나도 stdin이 닫힐 때까지 다음 메시지를 기다린다.
            # inbox를 봉인한 뒤 남은 지시가 있으면 새 턴으로 넣고, 없으면 stdin을 닫아 끝낸다.
            # 이미 stdin에 쓴 메시지는 닫은 뒤에도 처리되므로, EOF까지 읽으며 result를 더 받는다.
            if not channel.open:
                return
            if stop_requested():
                progress.lost(inbox.seal())
                channel.close()
                return
            texts = inbox.seal()
            if texts:
                deliver(texts)
                # 전달하다 claude가 끝난 것을 알았으면 다시 열지 않는다. 열어 두면 이 뒤의 send가 받은 것처럼 성공한다.
                if channel.open:
                    inbox.reopen()
            else:
                channel.close()

        fd = child.stdout.fileno()
        pending = b""
        while True:
            if signals and stopped_by is None:
                stopped_by = signals[0]
                progress.lost(inbox.seal())
                channel.close()
                stop_child(child)  # 끝나며 남긴 출력(오류 원문 등)은 아래에서 EOF까지 마저 읽는다.
            if channel.open:
                if interrupted_at is None and os.path.exists(opts.stop_file):
                    # worker stop: 새 지시를 막고 정식 중단을 요청한다. 턴이 끝나면 on_result가 stdin을 닫는다.
                    progress.lost(inbox.seal())
                    progress.stopping = True
                    interrupted_at = time.monotonic()
                    channel.send({"type": "control_request", "request_id": str(uuid.uuid4()),
                                  "request": {"subtype": "interrupt"}})
                elif interrupted_at is not None:
                    if time.monotonic() - interrupted_at > INTERRUPT_GRACE:
                        channel.close()
                else:
                    deliver(inbox.take())
            if not select.select([fd], [], [], 0.2)[0]:
                continue
            chunk = os.read(fd, 65536)
            if not chunk:
                break
            pending += chunk
            while b"\n" in pending:
                line, pending = pending.split(b"\n", 1)
                if record(trace, progress, line + b"\n") == "result":
                    on_result()
        if pending:
            record(trace, progress, pending)
        code = child.wait()
        code = 128 + stopped_by if stopped_by is not None else (128 - code if code < 0 else code)
        # claude가 스스로 끝났으면 아직 열린 inbox를 봉인해, 이 뒤의 send가 성공한 채 버려지지 않게 한다.
        channel.close()
        progress.lost(inbox.seal())
        # stdin에는 썼지만 claude가 읽기 전에 끝난 지시도 전달되지 않은 것으로 남긴다.
        progress.lost(list(progress.awaiting.values()))
        inbox.remove()
    with open(opts.report, "w", encoding="utf-8") as report:
        report.write(progress.report())
    notice = progress.limit_notice(code)
    if notice is not None:
        with open(opts.limit_file, "w", encoding="utf-8") as limit:
            limit.write(notice + "\n")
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
        self.peak = 0
        self.limits = RateLimits()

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
        self.peak = max(self.peak, context_tokens(event))
        self.limits.feed(event)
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
            summary = result_summary(event, self.peak, self.limits.summary())
            self.write("", "== {} {} {}".format(state, event.get("subtype", "?"), summary),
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


def following(alive_file, status_file):
    if not alive_file:
        return False
    # 워커를 띄운 명령은 끝날 때까지 이 파일에 잠금을 쥔다. worker의 worker_alive와 같은 판정이다.
    try:
        with open(alive_file, encoding="utf-8") as file:
            fcntl.flock(file, fcntl.LOCK_SH | fcntl.LOCK_NB)
        return False
    except BlockingIOError:
        pass
    except OSError:
        return False
    if status_file:
        try:
            with open(status_file, encoding="utf-8") as file:
                return file.read().strip() == "running"
        except OSError:
            return False
    return True


def read_lines(path, alive_file=None, status_file=None, interval=0.2):
    """파일을 줄 단위로 읽는다. 워커가 실행 중이면 끝날 때까지 새 줄을 기다린다."""
    while not os.path.exists(path):
        if not following(alive_file, status_file):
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
            if not following(alive_file, status_file):
                pending += file.read()
                for line in pending.splitlines(True):
                    yield line.decode("utf-8", "replace")
                return
            time.sleep(interval)


def watch(opts):
    renderer = Renderer(sys.stdout, sys.stdout.isatty(), not opts.no_thinking)
    try:
        for line in read_lines(opts.path, opts.alive_file, opts.status_file):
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
    for option in ("--label", "--model", "--session", "--cwd", "--trace", "--report", "--limit-file",
                   "--inbox", "--stop-file"):
        run_parser.add_argument(option, required=True)
    watch_parser = actions.add_parser("watch")
    watch_parser.add_argument("path")
    watch_parser.add_argument("--alive-file")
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
