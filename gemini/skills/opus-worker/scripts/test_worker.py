import fcntl
from fnmatch import fnmatchcase
import json
import os
from pathlib import Path
import shutil
import signal
import subprocess
import tempfile
import threading
import time
import unittest

WORKER = Path(__file__).resolve().parent / "worker"
HARNESS = WORKER.parents[4]
REPORT_READ = "Read(~/.orchestra/*/*/report-*.md)"

# claude 대신 실행된다. 받은 인자를 기록하고, 워커처럼 커밋 하나와 커밋하지 않은 변경을 남긴다.
# 진짜 claude처럼 stdin의 stream-json 메시지를 받을 때마다 턴을 돌고, result를 낸 뒤에는 stdin이 닫힐 때까지 기다린다.
# 받은 메시지는 STUB_INPUTS에 기록한다. 턴 실행 중 받은 user 메시지는 현재 턴에 흡수하고(result는 하나),
# 턴이 끝난 뒤 받은 메시지는 새 턴으로 돈다. interrupt 요청에는 error_during_execution result를 내고 EOF에서 exit 1로 끝난다.
# STUB_IGNORE_INTERRUPT=1이면 interrupt를 무시한다. result를 내지 않는 턴은 진짜 claude가 비정상 종료한 경우라 바로 끝난다.
# STUB_STREAM이 있으면 실측한 stream-json 형식의 이벤트를 낸다(full: result까지, noresult: result 없이).
# STUB_USAGE=1이면 메인·서브에이전트 assistant 이벤트에 usage를 싣고, STUB_ERROR_RESULT는 그 문구로 실패한 result를 낸다.
# STUB_LATE=1이면 턴 실행 중 받은 user 메시지를 흡수하지 않고, 턴이 끝난 뒤 새 턴으로 돈다(턴이 끝나는 순간 들어온 경우).
# STUB_SEND_AT_END(JSON 명령)가 있으면 첫 턴의 result를 내기 직전에 그 명령(worker send)을 실행하고 결과를 STUB_SEND_RESULT에 남긴다.
# STUB_RATE=1이면 첫 턴에 5시간 한도 사용률이 17%에서 18%로 바뀌는 rate_limit_event를 낸다.
STUB = """#!/usr/bin/env python3
import json, os, queue, subprocess, sys, threading, time
calls = os.environ["STUB_CALLS"]
with open(calls, "a", encoding="utf-8") as file:
    file.write(json.dumps({"args": sys.argv[1:], "cwd": os.getcwd(), "pid": os.getpid(),
                           "token": os.environ.get("CLAUDE_CODE_OAUTH_TOKEN")}) + "\\n")
if os.environ.get("STUB_TRAP") == "1":
    import signal
    def on_term(signum, frame):
        sys.stderr.write("종료 직전 오류\\n")
        sys.stderr.flush()
        os._exit(1)
    signal.signal(signal.SIGTERM, on_term)
if "--input-format" not in sys.argv:
    sys.exit(0)  # worker open이 여는 대화형 claude다.
stream = os.environ.get("STUB_STREAM")
replay = "--replay-user-messages" in sys.argv
received = queue.Queue()
def read_stdin():
    for line in sys.stdin.buffer:
        event = json.loads(line)
        with open(os.environ["STUB_INPUTS"], "a", encoding="utf-8") as file:
            file.write(json.dumps({"pid": os.getpid(), "event": event}, ensure_ascii=False) + "\\n")
        received.put(event)
    received.put(None)
threading.Thread(target=read_stdin, daemon=True).start()
def emit(event):
    print(json.dumps(event, ensure_ascii=False), flush=True)
def finish(code):
    # stdin을 읽는 스레드가 남아 있으면 인터프리터 종료가 abort로 끝날 수 있어 바로 끝낸다.
    sys.stdout.flush()
    sys.stderr.flush()
    os._exit(code)
def message(parent, *content):
    return {"parent_tool_use_id": parent, "message": {"content": list(content)}}
def echo(event):
    if replay:
        emit({"type": "user", "isReplay": True, "uuid": event.get("uuid"), "message": event["message"]})
def rate(five):
    emit({"type": "rate_limit_event", "rate_limit_info": {"status": "allowed", "rateLimitType": "five_hour",
          "unifiedWindows": {"five_hour": {"utilization": five}, "seven_day": {"utilization": 0.13}}}})
def is_interrupt(event):
    return event.get("type") == "control_request" and event["request"].get("subtype") == "interrupt"
closed = []
backlog = []
def turn(first, number):
    if stream and number == 1:
        emit({"type": "system", "subtype": "init", "model": "claude-opus-5-5", "session_id": "s-1", "cwd": os.getcwd(),
              "tools": [], "mcp_servers": []})
    echo(first)
    absorbed = []
    if stream:
        if os.environ.get("STUB_RATE") == "1" and number == 1:
            rate(0.17)
        cwd = os.getcwd()
        emit({"type": "assistant", **message(None, {"type": "thinking", "thinking": "비밀 사고 내용"},
              {"type": "tool_use", "id": "t1", "name": "Read", "input": {"file_path": cwd + "/app.txt"}})})
        emit({"type": "user", **message(None, {"type": "tool_result", "tool_use_id": "t1", "is_error": False,
              "content": "파일 본문 비밀"})})
        emit({"type": "assistant", **message(None, {"type": "tool_use", "id": "t2", "name": "Agent",
              "input": {"subagent_type": "Explore", "description": "코드 찾기", "prompt": "찾아라"}})})
        emit({"type": "assistant", **message("t2", {"type": "tool_use", "id": "t3", "name": "Bash",
              "input": {"command": "git push origin main"}})})
        emit({"type": "user", **message("t2", {"type": "tool_result", "tool_use_id": "t3", "is_error": True,
              "content": [{"type": "text", "text": "Permission to use Bash has been denied."}]})})
        if os.environ.get("STUB_USAGE") == "1":
            def usage(parent, fresh, created, read):
                event = {"type": "assistant", **message(parent, {"type": "text", "text": "중간 응답"})}
                event["message"]["usage"] = {"input_tokens": fresh, "cache_creation_input_tokens": created,
                                             "cache_read_input_tokens": read, "output_tokens": 500}
                emit(event)
            # 최대값이 마지막 메인 이벤트가 아니어야 마지막 값으로 덮어쓰는 결함을 잡는다.
            usage(None, 2000, 18000, 100000)
            usage("t2", 5000, 45000, 250000)
            usage(None, 100, 9900, 40000)
        emit({"type": "assistant", **message(None, {"type": "text", "text": "마지막 응답"})})
    else:
        print("워커 보고", flush=True)
    if os.environ.get("STUB_STDERR"):
        sys.stderr.write(os.environ["STUB_STDERR"] + "\\n")
        sys.stderr.flush()
    # 도구를 실행하는 동안처럼 기다린다. 이 사이에 들어온 지시는 이 턴에 흡수하고, interrupt는 턴을 끊는다.
    wait_file = os.environ.get("STUB_WAIT_FILE")
    deadline = time.monotonic() + (60 if os.environ.get("STUB_HANG") == "1" else 0)
    while (wait_file and not os.path.exists(wait_file)) or time.monotonic() < deadline:
        if closed:
            time.sleep(0.05)
            continue
        try:
            event = received.get(timeout=0.05)
        except queue.Empty:
            continue
        if event is None:
            closed.append(True)
        elif event.get("type") == "user" and os.environ.get("STUB_LATE") == "1":
            backlog.append(event)
        elif event.get("type") == "user":
            echo(event)
            absorbed.append(event["message"]["content"])
        elif is_interrupt(event) and os.environ.get("STUB_IGNORE_INTERRUPT") != "1":
            emit({"type": "control_response", "response": {"subtype": "success", "request_id": event["request_id"]}})
            # 진짜 claude가 끊긴 도구에 남기는 결과 문구(실측)다. 권한 문제가 아닌데 permission이라는 말이 들어 있다.
            emit({"type": "user", "message": {"role": "user", "content": [{
                "type": "tool_result", "tool_use_id": "toolu_interrupted", "is_error": True,
                "content": "The user doesn't want to proceed with this tool use. Correction to the text above: "
                           "this call was stopped while running, not refused before it ran. No permission prompt was involved.",
            }]}})
            emit({"type": "result", "subtype": "error_during_execution", "is_error": True, "num_turns": 1,
                  "duration_ms": 900, "total_cost_usd": 0.5, "usage": {}})
            return "interrupted"
    if os.environ.get("STUB_RATE") == "1" and number == 1:
        rate(0.18)
    if os.environ.get("STUB_SEND_AT_END") and number == 1:
        sent = subprocess.run(json.loads(os.environ["STUB_SEND_AT_END"]), capture_output=True, text=True)
        with open(os.environ["STUB_SEND_RESULT"], "w", encoding="utf-8") as file:
            json.dump({"code": sent.returncode, "stderr": sent.stderr}, file)
    has_result = stream == "full" or bool(os.environ.get("STUB_ERROR_RESULT"))
    if stream == "full":
        text = "최종 보고서\\n둘째 줄" if number == 1 else "추가 회차 {}: {}".format(number, first["message"]["content"])
        text += "".join("\\n반영: " + item for item in absorbed)
        emit({"type": "result", "subtype": "success", "is_error": False, "result": text,
              "num_turns": 7, "duration_ms": 125000, "total_cost_usd": 1.234 * number,
              "usage": {"input_tokens": 10, "cache_creation_input_tokens": 12000, "cache_read_input_tokens": 340000,
                        "output_tokens": 8100},
              "permission_denials": [{"tool_name": "Bash"}]})
    if os.environ.get("STUB_ERROR_RESULT"):
        emit({"type": "result", "subtype": "success", "is_error": True, "result": os.environ["STUB_ERROR_RESULT"],
              "num_turns": 1, "duration_ms": 900, "total_cost_usd": 0, "usage": {}})
    if os.environ.get("STUB_EDIT") == "1" and number == 1:
        with open("app.txt", "a", encoding="utf-8") as file:
            file.write("committed\\n")
        subprocess.run(["git", "commit", "-qam", "work"], check=True)
        with open("app.txt", "a", encoding="utf-8") as file:
            file.write("uncommitted\\n")
        open("new.txt", "w").close()
    if not has_result:
        finish(int(os.environ.get("STUB_EXIT", "0")))
    return "done"
number = 0
interrupted = False
while True:
    if backlog:
        event = backlog.pop(0)
    elif closed:
        break
    else:
        event = received.get()
        if event is None:
            break
    if event.get("type") == "user":
        number += 1
        interrupted = turn(event, number) == "interrupted" or interrupted
    elif is_interrupt(event):
        emit({"type": "control_response", "response": {"subtype": "success", "request_id": event["request_id"]}})
finish(1 if interrupted else int(os.environ.get("STUB_EXIT", "0")))
"""


class WorkerTests(unittest.TestCase):
    def setUp(self):
        work = tempfile.TemporaryDirectory()
        self.addCleanup(work.cleanup)
        self.root = Path(work.name).resolve()
        self.home = self.root / "home"
        self.repo = self.root / "shop"
        bin_dir = self.root / "bin"
        for path in (self.home, self.repo, bin_dir):
            path.mkdir()
        stub = bin_dir / "claude"
        stub.write_text(STUB, encoding="utf-8")
        stub.chmod(0o755)
        self.calls = self.root / "calls.jsonl"
        self.inputs = self.root / "inputs.jsonl"
        self.environment = {
            **os.environ,
            "HOME": str(self.home),
            "PATH": f"{bin_dir}{os.pathsep}{os.environ['PATH']}",
            "STUB_CALLS": str(self.calls),
            "STUB_INPUTS": str(self.inputs),
            "GIT_CONFIG_GLOBAL": os.devnull,
            "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@example.com",
            "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@example.com",
        }
        self.environment.pop("CLAUDE_CONFIG_DIR", None)
        self.environment.pop("CLAUDE_CODE_OAUTH_TOKEN", None)
        self.git("init", "-q", "-b", "main")
        (self.repo / "app.txt").write_text("base\n", encoding="utf-8")
        self.git("add", "-A")
        self.git("commit", "-qm", "init")
        self.task = self.home / ".orchestra/shop/feat-12-login"

    def git(self, *args, cwd=None):
        return subprocess.run(
            ["git", *args], cwd=cwd or self.repo, env=self.environment, capture_output=True, text=True, check=True,
        ).stdout

    def worker(self, *args, stdin=None, cwd=None, **environment):
        return subprocess.run(
            [WORKER, *args], cwd=cwd or self.repo, env={**self.environment, **environment},
            input=stdin, capture_output=True, text=True,
        )

    def last_call(self):
        return json.loads(self.calls.read_text(encoding="utf-8").splitlines()[-1])

    def received(self, pid=None):
        """claude(스텁)가 stdin으로 받은 이벤트. pid를 주지 않으면 마지막으로 띄운 claude의 것이다."""
        pid = pid or self.last_call()["pid"]
        if not self.inputs.exists():
            return []
        records = [json.loads(line) for line in self.inputs.read_text(encoding="utf-8").splitlines()]
        return [record["event"] for record in records if record["pid"] == pid]

    def prompts(self, pid=None):
        """claude가 stdin으로 받은 user 메시지 본문."""
        return [event["message"]["content"] for event in self.received(pid) if event["type"] == "user"]

    def assert_prompt(self, expected):
        """마지막 claude가 첫 stdin 메시지로 이 프롬프트를 받았고, argv로는 받지 않았다."""
        call = self.last_call()
        self.assertEqual(self.prompts()[0], expected)
        self.assertNotIn(expected, call["args"])
        self.assertEqual(call["args"][0], "-p")
        self.assertEqual(call["args"][call["args"].index("--input-format") + 1], "stream-json")

    def start(self, *args, stdin, cwd=None, **environment):
        """worker를 백그라운드로 띄우고 claude가 실행될 때까지 기다린다."""
        process = self.spawn(*args, stdin=stdin, cwd=cwd, **environment)
        self.wait_until(self.calls.exists)
        return process

    def spawn(self, *args, stdin, cwd=None, stderr=subprocess.DEVNULL, **environment):
        """worker를 백그라운드로 띄우고 기다리지 않는다."""
        process = subprocess.Popen(
            [WORKER, *args], cwd=cwd or self.repo, env={**self.environment, **environment},
            stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=stderr, start_new_session=True,
        )
        self.addCleanup(process.wait)
        self.addCleanup(lambda: process.poll() is None and os.killpg(process.pid, signal.SIGKILL))
        self.addCleanup(lambda: process.stdout.close())
        process.stdin.write(stdin.encode())
        process.stdin.close()
        process.stdin = None  # Python 3.9의 communicate()가 이미 닫힌 stdin을 flush하다 실패하지 않게 비운다.
        return process

    def race(self, *args, **environment):
        """같은 명령 다섯을 한꺼번에 띄우고 넷이 끝나기를 기다려, 남은 하나와 끝난 넷의 (종료 코드, stderr)를 돌려준다."""
        processes = [self.spawn(*args, stdin="브리핑\n", stderr=subprocess.PIPE, **environment) for _ in range(5)]
        for process in processes:
            self.addCleanup(process.stderr.close)
        self.wait_until(lambda: sum(process.poll() is not None for process in processes) == 4)
        ended = [process for process in processes if process.poll() is not None]
        left = [process for process in processes if process not in ended]
        return left, [(process.returncode, process.stderr.read().decode()) for process in ended]

    def hold_setup(self, exit_code=0):
        """워크트리를 만드는 git이 post-checkout 훅에서 기다리게 해, claude를 띄우기 전 구간을 붙잡는다. 돌려준 파일을 만들면 풀린다."""
        release = self.root / "release"
        hook = self.repo / ".git/hooks/post-checkout"
        hook.write_text(f'#!/bin/sh\nwhile [ ! -e "{release}" ]; do sleep 0.05; done\nexit {exit_code}\n', encoding="utf-8")
        hook.chmod(0o755)
        return release

    def watch(self, name, cwd=None):
        process = subprocess.Popen(
            [WORKER, "watch", name], cwd=cwd or self.repo, env=self.environment,
            stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
        )
        self.addCleanup(lambda: process.poll() is None and process.kill())
        return process

    def claude_runs(self):
        return len(self.calls.read_text(encoding="utf-8").splitlines()) if self.calls.exists() else 0

    @staticmethod
    def trace_has(path, text):
        return path.exists() and text in path.read_text(encoding="utf-8")

    @staticmethod
    def wait_until(condition):
        deadline = time.monotonic() + 10
        while not condition() and time.monotonic() < deadline:
            time.sleep(0.05)

    def permits(self, command):
        """마지막으로 띄운 워커가 이 셸 명령을 묻지 않고 실행하는지. Claude Code처럼 `*`를 임의 문자열로 대조한다."""
        args = self.last_call()["args"]
        allowed = args[args.index("--allowedTools") + 1:args.index("--disallowedTools")]
        denied = args[args.index("--disallowedTools") + 1:]
        matches = lambda rules: any(fnmatchcase(f"Bash({command})", rule) for rule in rules)
        return matches(allowed) and not matches(denied)

    READS = ("git diff main", "git show origin/develop:calc.py", "git ls-tree -r --name-only origin/develop")
    # 읽기 전용으로 보이지만 파일을 쓰거나 다른 명령을 실행하는 형태. git grep은 -O를 가려낼 수 없어 통째로 적지 않는다.
    WRITES = (
        "git diff --output=x", "git log --oneline --output=x", "git show HEAD --output=x",
        "git grep -Orm x", "git grep -nOrm x", "git grep --op=rm x", "git grep x",
    )

    def test_new_runs_one_worker_on_its_own_branch_and_returns_three_lines(self):
        result = self.worker("new", "feat/12-login", "-", stdin="목표: 로그인\n", STUB_EDIT="1")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout.splitlines()[-3:], [
            "status: finished", f"worktree: {self.task / 'wt'}", f"report: {self.task / 'report-0.md'}",
        ])
        # stream-json이 아닌 출력(CLI 오류 등)도 보고서에 그대로 남는다.
        self.assertEqual((self.task / "report-0.md").read_text(encoding="utf-8"), "워커 보고\n")

        call = self.last_call()
        args = call["args"]
        self.assertEqual(Path(call["cwd"]), self.task / "wt")
        # 리뷰어가 기준 커밋부터의 변경을 보도록 첫 프롬프트 앞에 기준 커밋을 알려 준다.
        base = (self.task / "base").read_text().strip()
        self.assertEqual(base, self.git("rev-parse", "main").strip())
        self.assert_prompt(f"이 작업의 기준 커밋은 {base}이다.\n\n목표: 로그인")
        self.assertEqual((self.task / "brief.md").read_text(encoding="utf-8"), "목표: 로그인\n")
        self.assertEqual(args[args.index("--model") + 1], "opus")
        self.assertEqual(args[args.index("--permission-prompts") + 1], "none")
        system_prompt = args[args.index("--append-system-prompt") + 1]
        self.assertEqual(system_prompt, (WORKER.parents[1] / "references/worker-rules.md").read_text(encoding="utf-8").rstrip("\n"))
        # 구현 워커는 MCP만 빼고, 워커 안 리뷰어와 가드 훅이 든 사용자 설정은 그대로 싣는다.
        self.assertIn("--strict-mcp-config", args)
        self.assertNotIn("--setting-sources", args)
        self.assertEqual(args[args.index("--session-id") + 1], (self.task / "session").read_text().strip())

        # 워커의 커밋은 요청한 이름의 브랜치에만 있고, 원래 체크아웃은 그대로다.
        self.assertEqual(self.git("log", "--format=%s", "feat/12-login").splitlines(), ["work", "init"])
        self.assertEqual(self.git("log", "--format=%s", "main").splitlines(), ["init"])
        self.assertEqual(self.git("status", "--short"), "")

    def test_new_starts_from_the_checkout_it_is_called_in(self):
        # 사용자가 작업 중인 linked worktree에서 부르면, 메인 체크아웃이 아니라 그 워크트리의 커밋에서 갈라진다.
        current = self.root / "current"
        self.git("worktree", "add", "-q", str(current), "-b", "feat/current")
        (current / "ahead.txt").write_text("ahead\n", encoding="utf-8")
        self.git("add", "-A", cwd=current)
        self.git("commit", "-qm", "ahead of main", cwd=current)
        result = self.worker("new", "feat/12-login", "-", stdin="브리핑\n", cwd=current, STUB_EDIT="1")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(
            self.git("log", "--format=%s", "feat/12-login").splitlines(), ["work", "ahead of main", "init"],
        )
        # diff의 기준도 그 커밋이라, 사용자가 이미 해 둔 변경은 워커의 변경으로 나오지 않는다.
        diff = self.worker("diff", "feat/12-login").stdout
        self.assertIn("+committed", diff)
        self.assertNotIn("ahead.txt", diff)

    def test_new_leaves_no_record_when_the_brief_cannot_be_read(self):
        result = self.worker("new", "feat/12-login", str(self.root / "missing.md"))
        self.assertNotEqual(result.returncode, 0)
        self.assertFalse(self.task.exists())
        self.assertEqual(self.worker("new", "feat/12-login", "-", stdin="브리핑\n").returncode, 0)

    def test_status_tells_a_killed_worker_from_a_running_one(self):
        process = self.start("new", "feat/12-login", "-", stdin="브리핑\n", STUB_HANG="1")
        self.addCleanup(lambda: subprocess.run(["pkill", "-KILL", "-g", str(process.pid)]))
        self.assertEqual(self.worker("status", "feat/12-login").stdout.splitlines()[0], "status: running")
        # 명령만 강제 종료되고 그것이 띄운 claude는 남은 경우다. 남은 프로세스가 워커 행세를 하지 않는다.
        os.kill(process.pid, signal.SIGKILL)
        process.wait()
        os.kill(self.last_call()["pid"], 0)
        self.assertEqual((self.task / "status").read_text(encoding="utf-8").strip(), "running")
        self.assertEqual(self.worker("status", "feat/12-login").stdout.splitlines()[0], "status: dead")

    def test_a_worker_killed_while_being_set_up_is_dead_though_its_git_hook_lives_on(self):
        release = self.hold_setup()
        self.addCleanup(release.touch)
        process = self.spawn("new", "feat/12-login", "-", stdin="브리핑\n")
        self.wait_until(lambda: self.worker("status", "feat/12-login").stdout.startswith("status: starting"))
        os.kill(process.pid, signal.SIGKILL)
        process.wait()
        self.assertEqual((self.task / "status").read_text(encoding="utf-8").strip(), "starting")
        self.assertEqual(self.worker("status", "feat/12-login").stdout.splitlines()[0], "status: dead")

    def test_a_terminated_worker_command_stops_its_worker(self):
        for number, sig in enumerate((signal.SIGTERM, signal.SIGINT, signal.SIGHUP)):
            with self.subTest(signal=sig.name):
                name = f"feat/stop-{number}"
                task = self.home / f".orchestra/shop/feat-stop-{number}"
                if self.calls.exists():
                    self.calls.unlink()
                process = self.start(
                    "new", name, "-", stdin="브리핑\n", STUB_STREAM="noresult", STUB_HANG="1", STUB_TRAP="1",
                )
                claude = self.last_call()["pid"]
                self.wait_until(lambda: self.trace_has(task / "trace-0.jsonl", "마지막 응답"))
                # 실행 중에도 이번 회차의 보고서가 있어, status와 회차 수가 이 회차를 가리킨다.
                self.assertIn(f"latest_report: {task / 'report-0.md'}", self.worker("status", name).stdout)
                self.assertIn(f"{name}\tnew\trunning\t1\t", self.worker("ls").stdout)
                os.kill(process.pid, sig)  # 프로세스 그룹이 아니라 worker 명령 하나만 끝낸다.
                output = process.communicate(timeout=15)[0].decode()
                with self.assertRaises(ProcessLookupError):
                    os.kill(claude, 0)
                code = 128 + sig
                self.assertEqual(output.splitlines()[-3], f"status: failed({code})")
                self.assertEqual(self.worker("status", name).stdout.splitlines()[0], f"status: failed({code})")
                # 끊긴 회차도 마지막 응답 텍스트와, claude가 끝나며 남긴 출력이 보고서에 남는다.
                self.assertEqual(
                    (task / "report-0.md").read_text(encoding="utf-8"),
                    "마지막 응답\n\n---\nJSON이 아닌 출력 원문:\n\n종료 직전 오류\n",
                )

    def test_stop_ends_a_running_worker_and_marks_it_stopped(self):
        process = self.start(
            "new", "feat/12-login", "-", stdin="브리핑\n", STUB_STREAM="noresult", STUB_HANG="1", STUB_TRAP="1",
        )
        claude = self.last_call()["pid"]
        self.wait_until(lambda: self.trace_has(self.task / "trace-0.jsonl", "마지막 응답"))
        started = time.monotonic()
        stop = self.worker("stop", "feat/12-login")
        self.assertEqual(stop.returncode, 0, stop.stderr)
        self.assertEqual(stop.stdout.splitlines(), ["status: stopped"])
        # TERM을 보내기 전에 정식 중단을 요청하고, claude가 그 요청으로 턴을 끝내면 기다리지 않고 돌아온다.
        self.assertLess(time.monotonic() - started, 8)
        self.assertIn("interrupt", [event.get("request", {}).get("subtype") for event in self.received(claude)])
        self.assertTrue(self.trace_has(self.task / "trace-0.jsonl", "error_during_execution"))
        self.assertFalse(self.trace_has(self.task / "trace-0.jsonl", "종료 직전 오류"))
        # stop이 돌아왔을 때는 claude까지 끝나 있다.
        with self.assertRaises(ProcessLookupError):
            os.kill(claude, 0)
        output = process.communicate(timeout=15)[0].decode()
        self.assertEqual(output.splitlines()[-3:], [
            "status: stopped", f"worktree: {self.task / 'wt'}", f"report: {self.task / 'report-0.md'}",
        ])
        # 중단으로 끊긴 도구는 권한 거부가 아니라 중단으로 보인다.
        self.assertIn("  ✗ 중단: ?", output.splitlines())
        self.assertNotIn("  ✗ 권한 거부: ?", output.splitlines())
        self.assertEqual(self.worker("status", "feat/12-login").stdout.splitlines()[0], "status: stopped")
        self.assertIn("feat/12-login\tnew\tstopped\t1\t", self.worker("ls").stdout)
        # 끊은 워커도 같은 세션으로 이어 쓸 수 있고, 다음 회차는 stopped로 남지 않는다.
        follow = self.worker("fix", "feat/12-login", "이어서")
        self.assertEqual(follow.stdout.splitlines()[-3], "status: finished")
        args = self.last_call()["args"]
        self.assertEqual(args[args.index("--resume") + 1], (self.task / "session").read_text().strip())

    def test_stop_terminates_a_worker_that_ignores_the_interrupt(self):
        process = self.start(
            "new", "feat/12-login", "-", stdin="브리핑\n",
            STUB_STREAM="noresult", STUB_HANG="1", STUB_TRAP="1", STUB_IGNORE_INTERRUPT="1",
        )
        claude = self.last_call()["pid"]
        self.wait_until(lambda: self.trace_has(self.task / "trace-0.jsonl", "마지막 응답"))
        stop = subprocess.Popen(
            [WORKER, "stop", "feat/12-login"], cwd=self.repo, env=self.environment,
            stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
        )
        self.addCleanup(lambda: stop.poll() is None and stop.kill())
        # 끊는 동안 들어온 지시는 받지 않는다. 받은 척하고 버리지 않게 실패로 알린다.
        self.wait_until(lambda: (self.task / "stop-requested").exists())
        refused = self.worker("send", "feat/12-login", "더 해줘")
        self.assertEqual(refused.returncode, 1)
        self.assertIn("worker fix feat/12-login -", refused.stderr)
        out, err = stop.communicate(timeout=60)
        self.assertEqual(stop.returncode, 0, err)
        self.assertEqual(out.splitlines(), ["status: stopped"])
        with self.assertRaises(ProcessLookupError):
            os.kill(claude, 0)
        # 중단 요청을 무시한 claude는 TERM으로 끝났다.
        self.assertTrue(self.trace_has(self.task / "trace-0.jsonl", "종료 직전 오류"))
        self.assertNotIn("더 해줘", self.prompts(claude))
        self.assertEqual(process.communicate(timeout=15)[0].decode().splitlines()[-3], "status: stopped")
        self.assertEqual(self.worker("fix", "feat/12-login", "이어서").stdout.splitlines()[-3], "status: finished")

    def test_an_instruction_the_worker_never_read_is_reported_as_undelivered(self):
        # send는 성공했고 지시도 claude의 stdin까지 갔지만, claude가 읽기(replay) 전에 강제로 끝난 경우다.
        process = self.start(
            "new", "feat/12-login", "-", stdin="브리핑\n",
            STUB_STREAM="noresult", STUB_HANG="1", STUB_TRAP="1", STUB_IGNORE_INTERRUPT="1", STUB_LATE="1",
        )
        claude = self.last_call()["pid"]
        self.wait_until(lambda: self.trace_has(self.task / "trace-0.jsonl", "마지막 응답"))
        self.assertEqual(self.worker("send", "feat/12-login", "읽히지 못한 지시").returncode, 0)
        self.wait_until(lambda: "읽히지 못한 지시" in self.prompts(claude))
        stop = self.worker("stop", "feat/12-login")
        self.assertEqual(stop.stdout.splitlines(), ["status: stopped"], stop.stderr)
        output = process.communicate(timeout=15)[0].decode().splitlines()
        # 조용히 사라지지 않고 진행 줄과 보고서에 남는다. 전달됐다는 줄은 나오지 않는다.
        self.assertIn("  ✉ 전달하지 못한 추가 지시: 읽히지 못한 지시", output)
        self.assertNotIn("  ✉ 추가 지시 전달: 읽히지 못한 지시", output)
        self.assertIn(
            "전달하지 못한 추가 지시:\n\n읽히지 못한 지시\n", (self.task / "report-0.md").read_text(encoding="utf-8"),
        )

    def test_send_puts_an_instruction_into_the_running_worker(self):
        release = self.root / "release"
        process = self.start("new", "feat/12-login", "-", stdin="브리핑\n", STUB_STREAM="full", STUB_WAIT_FILE=str(release))
        claude = self.last_call()["pid"]
        trace = self.task / "trace-0.jsonl"
        self.wait_until(lambda: self.trace_has(trace, "마지막 응답"))
        # 긴 지시는 fix처럼 heredoc으로 넘기고, 따옴표·변수·백틱은 글자 그대로 들어간다.
        instruction = '보고서 마지막 줄에 "SEND-OK"라고 써라 $HOME `pwd`'
        sent = self.worker("send", "feat/12-login", "-", stdin=instruction + "\n")
        self.assertEqual(sent.returncode, 0, sent.stderr)
        self.wait_until(lambda: self.trace_has(trace, "SEND-OK"))
        release.touch()
        output = process.communicate(timeout=15)[0].decode()
        # 같은 claude 프로세스가 첫 프롬프트에 이어 추가 지시를 받았고, 그 턴의 result에 반영됐다.
        self.assertEqual(self.prompts(claude)[1:], [instruction])
        self.assertEqual(len(self.calls.read_text(encoding="utf-8").splitlines()), 1)
        lines = output.splitlines()
        self.assertEqual([line for line in lines if "✉" in line], [f"  ✉ 추가 지시 전달: {instruction}"])
        self.assertEqual(lines[-3], "status: finished")
        self.assertEqual(
            (self.task / "report-0.md").read_text(encoding="utf-8"), f"최종 보고서\n둘째 줄\n반영: {instruction}\n",
        )
        self.assertIn(f"[지시] {instruction}", self.worker("watch", "feat/12-login").stdout)

    def test_fix_refuses_a_running_worker_and_points_to_send(self):
        release = self.root / "release"
        process = self.start("new", "feat/12-login", "-", stdin="브리핑\n", STUB_STREAM="full", STUB_WAIT_FILE=str(release))
        self.wait_until(lambda: self.trace_has(self.task / "trace-0.jsonl", "마지막 응답"))
        result = self.worker("fix", "feat/12-login", "더 해줘")
        self.assertEqual(result.returncode, 1)
        self.assertIn("worker send feat/12-login -", result.stderr)
        # 같은 세션을 두 번째 claude로 띄우지 않았고, 돌던 회차의 기록도 그대로다.
        self.assertEqual(len(self.calls.read_text(encoding="utf-8").splitlines()), 1)
        self.assertEqual((self.task / "status").read_text(encoding="utf-8").strip(), "running")
        release.touch()
        self.assertEqual(process.communicate(timeout=15)[0].decode().splitlines()[-3], "status: finished")
        self.assertEqual(sorted(path.name for path in self.task.glob("report-*.md")), ["report-0.md"])

    def test_a_worker_over_the_running_limit_is_refused_and_leaves_no_record(self):
        docs = self.root / "docs"
        docs.mkdir()
        self.worker("new", "feat/12-login", "-", stdin="브리핑\n", STUB_STREAM="full")
        release = self.root / "release"
        hold = {"STUB_STREAM": "full", "STUB_WAIT_FILE": str(release)}
        first = self.spawn("new", "feat/a", "-", stdin="브리핑\n", **hold)
        self.wait_until(lambda: self.claude_runs() == 2)
        second = self.spawn("new", "feat/b", "-", stdin="브리핑\n", **hold)
        self.wait_until(lambda: self.claude_runs() == 3)
        # 다른 폴더의 읽기 전용 워커도 같은 상한에 든다.
        third = self.spawn("run", "review", "-", stdin="질문\n", cwd=docs, **hold)
        self.wait_until(lambda: self.claude_runs() == 4)

        refused = self.worker("new", "feat/d", "-", stdin="브리핑\n", **hold)
        self.assertEqual(refused.returncode, 1)
        self.assertIn("실행 중인 워커가 이미 3개임 (상한 3개)", refused.stderr)
        for running in ("shop/feat/a", "shop/feat/b", "docs/review"):
            self.assertIn(running, refused.stderr)
        self.assertFalse((self.home / ".orchestra/shop/feat-d").exists())
        self.assertEqual(self.git("branch", "--list", "feat/d"), "")
        self.assertEqual(self.worker("run", "cto", "-", stdin="질문\n", cwd=docs, **hold).returncode, 1)
        self.assertFalse((self.home / ".orchestra/docs/cto").exists())
        # 끝난 워커를 잇는 fix도 워커를 하나 더 띄우므로 거부하고, 끝난 회차의 기록은 그대로 둔다.
        resumed = self.worker("fix", "feat/12-login", "이어서", **hold)
        self.assertEqual(resumed.returncode, 1)
        self.assertIn("상한 3개", resumed.stderr)
        self.assertEqual((self.task / "status").read_text(encoding="utf-8").strip(), "finished")
        self.assertEqual(sorted(path.name for path in self.task.glob("report-*.md")), ["report-0.md"])
        self.assertEqual(self.claude_runs(), 4)

        # 강제 종료돼 status가 running으로 남은 워커는 세지 않는다.
        os.killpg(third.pid, signal.SIGKILL)
        third.wait()
        self.assertEqual((self.home / ".orchestra/docs/review/status").read_text(encoding="utf-8").strip(), "running")
        fourth = self.spawn("new", "feat/d", "-", stdin="브리핑\n", **hold)
        self.wait_until(lambda: self.claude_runs() == 5)
        release.touch()
        for process in (first, second, fourth):
            self.assertEqual(process.communicate(timeout=15)[0].decode().splitlines()[-3], "status: finished")
        self.assertEqual(self.worker("fix", "feat/12-login", "이어서", **hold).stdout.splitlines()[-3], "status: finished")

    def test_workers_started_at_the_same_moment_do_not_pass_the_limit_together(self):
        docs = self.root / "docs"
        docs.mkdir()
        release = self.root / "release"
        processes = [
            self.spawn(
                "run", f"review-{number}", "-", stdin="질문\n", cwd=docs,
                WORKER_MAX_RUNNING="2", STUB_STREAM="full", STUB_WAIT_FILE=str(release),
            )
            for number in range(6)
        ]
        self.wait_until(lambda: sum(process.poll() is not None for process in processes) == 4 and self.claude_runs() == 2)
        refused = [process for process in processes if process.poll() is not None]
        self.assertEqual([process.returncode for process in refused], [1] * 4)
        self.assertEqual(self.claude_runs(), 2)
        self.assertEqual(len(list((self.home / ".orchestra/docs").iterdir())), 2)
        release.touch()
        for process in processes:
            if process not in refused:
                self.assertEqual(process.communicate(timeout=15)[0].decode().splitlines()[-3], "status: finished")

    def test_a_worker_still_being_set_up_holds_a_slot_and_takes_no_stop_or_send(self):
        release = self.hold_setup()
        process = self.spawn("new", "feat/12-login", "-", stdin="브리핑\n", STUB_STREAM="full")
        self.wait_until(lambda: self.worker("status", "feat/12-login").stdout.startswith("status: starting"))
        self.assertEqual(self.worker("status", "feat/12-login").stdout.splitlines()[0], "status: starting")

        stopped = self.worker("stop", "feat/12-login")
        self.assertEqual(stopped.returncode, 1)
        self.assertIn("실행 중이 아님 (status: starting)", stopped.stderr)
        self.assertFalse((self.task / "stop-requested").exists())
        # send는 fix로, fix는 send로 떠넘기지 않게, 띄우는 중에는 send가 다시 send하라고 알린다.
        sent = self.worker("send", "feat/12-login", "추가 지시")
        self.assertEqual(sent.returncode, 1)
        self.assertIn("아직 띄우는 중임 (status: starting)", sent.stderr)
        self.assertNotIn("worker fix", sent.stderr)
        for command in (("fix", "feat/12-login", "이어서"), ("open", "feat/12-login"), ("rm", "feat/12-login")):
            result = self.worker(*command)
            self.assertEqual(result.returncode, 1)
            self.assertIn("아직 실행 중임", result.stderr)
        docs = self.root / "docs"
        docs.mkdir()
        refused = self.worker("run", "review", "-", stdin="질문\n", cwd=docs, WORKER_MAX_RUNNING="1")
        self.assertEqual(refused.returncode, 1)
        self.assertIn("shop/feat/12-login", refused.stderr)
        self.assertEqual(self.claude_runs(), 0)

        release.touch()
        self.assertEqual(process.communicate(timeout=15)[0].decode().splitlines()[-3], "status: finished")
        self.assertEqual(self.claude_runs(), 1)

    def test_a_limit_that_is_not_a_positive_number_is_reported(self):
        for value in ("abc", "0", ""):
            with self.subTest(value=value):
                result = self.worker("new", "feat/12-login", "-", stdin="브리핑\n", WORKER_MAX_RUNNING=value)
                if value == "":  # 빈 값은 정하지 않은 것으로 보고 기본 상한을 쓴다.
                    self.assertEqual(result.stdout.splitlines()[-3], "status: finished")
                    continue
                self.assertEqual(result.returncode, 1)
                self.assertIn(f"WORKER_MAX_RUNNING은 1 이상의 정수여야 함: {value}", result.stderr)
                self.assertFalse(self.task.exists())

    def test_a_name_started_several_times_at_once_becomes_one_worker(self):
        docs = self.root / "docs"
        docs.mkdir()
        cases = (
            (("new", "feat/12-login", "-"), self.repo, self.task),
            (("run", "review", "-"), docs, self.home / ".orchestra/docs/review"),
        )
        for number, (command, cwd, record) in enumerate(cases, start=1):
            with self.subTest(command=command[0]):
                release = self.root / f"release-{number}"
                left, refused = self.race(*command, cwd=cwd, STUB_STREAM="full", STUB_WAIT_FILE=str(release))
                for code, stderr in refused:
                    self.assertEqual(code, 1)
                    self.assertIn("기록이 이미 있음", stderr)
                self.assertEqual(len(refused), 4)
                self.wait_until(lambda: self.claude_runs() == number)
                release.touch()
                # 거부된 넷이 남은 워커의 기록이나 워크트리를 건드리지 않아, 남은 워커가 끝까지 돈다.
                self.assertEqual(left[0].communicate(timeout=15)[0].decode().splitlines()[-3], "status: finished")
                self.assertEqual(self.claude_runs(), number)
                self.assertEqual(sorted(path.name for path in record.glob("report-*.md")), ["report-0.md"])
                self.assertIn("최종 보고서", (record / "report-0.md").read_text(encoding="utf-8"))
        self.assertTrue((self.task / "wt/app.txt").is_file())

    def test_a_worker_resumed_several_times_at_once_gets_one_more_round(self):
        self.worker("new", "feat/12-login", "-", stdin="브리핑\n", STUB_STREAM="full")
        release = self.root / "release"
        left, refused = self.race("fix", "feat/12-login", "이어서", STUB_STREAM="full", STUB_WAIT_FILE=str(release))
        for code, stderr in refused:
            self.assertEqual(code, 1)
            self.assertIn("아직 실행 중임", stderr)
        self.assertEqual(len(refused), 4)
        self.wait_until(lambda: self.claude_runs() == 2)
        release.touch()
        self.assertEqual(left[0].communicate(timeout=15)[0].decode().splitlines()[-3], "status: finished")
        # 같은 세션을 claude 둘이 함께 잇지 않았다.
        self.assertEqual(self.claude_runs(), 2)
        self.assertEqual(sorted(path.name for path in self.task.glob("report-*.md")), ["report-0.md", "report-1.md"])

    def test_a_killed_workers_pid_taken_by_another_process_is_not_seen_as_the_worker(self):
        process = self.start("new", "feat/12-login", "-", stdin="브리핑\n", STUB_HANG="1")
        os.killpg(process.pid, signal.SIGKILL)
        process.wait()
        # status가 running으로 남은 기록의 pid를, 그 뒤에 뜬 다른 프로세스가 받은 상황이다.
        other = subprocess.Popen(["sleep", "60"])
        self.addCleanup(other.wait)
        self.addCleanup(other.kill)
        (self.task / "pid").write_text(f"{other.pid}\n", encoding="utf-8")
        self.assertEqual((self.task / "status").read_text(encoding="utf-8").strip(), "running")

        self.assertEqual(self.worker("status", "feat/12-login").stdout.splitlines()[0], "status: dead")
        # stop이 워커가 아닌 그 프로세스를 끝내지 않는다.
        stopped = self.worker("stop", "feat/12-login")
        self.assertEqual(stopped.returncode, 1)
        self.assertIn("실행 중이 아님 (status: dead)", stopped.stderr)
        self.assertIsNone(other.poll())
        # 실행 중인 워커로 세지 않아 상한 한 자리를 차지하지 않는다.
        docs = self.root / "docs"
        docs.mkdir()
        counted = self.worker("run", "review", "-", stdin="질문\n", cwd=docs, WORKER_MAX_RUNNING="1", STUB_STREAM="full")
        self.assertEqual(counted.stdout.splitlines()[-3], "status: finished", counted.stderr)

    def test_a_process_left_over_from_an_earlier_round_does_not_hold_up_the_next_round(self):
        self.worker("new", "feat/12-login", "-", stdin="브리핑\n", STUB_STREAM="full")
        # 앞 회차가 남긴 프로세스가 그 회차의 잠금 파일을 아직 쥐고 있는 상황이다.
        with open(self.task / "alive") as leftover:
            fcntl.flock(leftover, fcntl.LOCK_EX)
            process = self.spawn("fix", "feat/12-login", "이어서", stdin="", STUB_STREAM="full")
            self.assertEqual(process.communicate(timeout=15)[0].decode().splitlines()[-3], "status: finished")
            self.assertEqual(self.worker("status", "feat/12-login").stdout.splitlines()[0], "status: finished")

    def test_rm_waits_while_another_command_is_starting_a_worker(self):
        docs = self.root / "docs"
        docs.mkdir()
        record = self.home / ".orchestra/docs/review"
        self.worker("run", "review", "-", stdin="질문\n", cwd=docs, STUB_STREAM="full")
        # 워커를 띄우는 명령이 쥐는 잠금이다. 그 명령이 이 워커를 fix로 이으려는 것일 수 있으므로 rm은 끝나기를 기다린다.
        with open(self.home / ".orchestra/.lock", "w") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX)
            remove = subprocess.Popen([WORKER, "rm", "review"], cwd=docs, env=self.environment)
            self.addCleanup(remove.wait)
            time.sleep(0.5)
            self.assertIsNone(remove.poll())
            self.assertTrue(record.exists())
        self.assertEqual(remove.wait(timeout=15), 0)
        self.assertFalse(record.exists())

    def test_rm_keeps_a_worker_that_was_started_while_it_waited(self):
        docs = self.root / "docs"
        docs.mkdir()
        record = self.home / ".orchestra/docs/review"
        self.worker("run", "review", "-", stdin="질문\n", cwd=docs, STUB_STREAM="full")
        with open(self.home / ".orchestra/.lock", "w") as lock, open(record / "alive", "w") as alive:
            fcntl.flock(lock, fcntl.LOCK_EX)
            remove = subprocess.Popen(
                [WORKER, "rm", "review"], cwd=docs, env=self.environment, stderr=subprocess.PIPE, text=True,
            )
            time.sleep(0.5)
            # rm이 기다리는 동안, 먼저 잠금을 쥔 fix가 이 워커를 띄우는 중으로 적은 상황이다.
            fcntl.flock(alive, fcntl.LOCK_EX)
            (record / "status").write_text("starting\n", encoding="utf-8")
            fcntl.flock(lock, fcntl.LOCK_UN)
            self.assertIn("아직 실행 중임", remove.communicate(timeout=15)[1])
        self.assertEqual(remove.returncode, 1)
        self.assertTrue((record / "report-0.md").exists())

    def test_fix_does_not_bring_back_a_worker_removed_while_it_waited_to_start(self):
        docs = self.root / "docs"
        docs.mkdir()
        record = self.home / ".orchestra/docs/review"
        self.worker("run", "review", "-", stdin="질문\n", cwd=docs, STUB_STREAM="full")
        # fix가 이을 수 있는지 확인을 마치고 잠금 앞에서 기다리는 동안, 먼저 잠금을 쥔 rm이 기록을 지운 상황이다.
        with open(self.home / ".orchestra/.lock", "w") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX)
            fix = self.spawn("fix", "review", "이어서", stdin="", cwd=docs, stderr=subprocess.PIPE, STUB_STREAM="full")
            time.sleep(0.5)
            shutil.rmtree(record)
        self.assertIn("'review' 워커가 없음", fix.communicate(timeout=15)[1].decode())
        self.assertEqual(fix.returncode, 1)
        self.assertFalse(record.exists())
        self.assertEqual(self.claude_runs(), 1)

    def test_send_refuses_a_worker_that_is_not_running(self):
        self.worker("new", "feat/12-login", "-", stdin="브리핑\n", STUB_STREAM="full")
        result = self.worker("send", "feat/12-login", "더 해줘")
        self.assertEqual(result.returncode, 1)
        self.assertIn("실행 중이 아님 (status: finished)", result.stderr)
        self.assertIn("worker fix feat/12-login -", result.stderr)
        self.assertEqual(len(self.calls.read_text(encoding="utf-8").splitlines()), 1)
        self.assertEqual(sorted(path.name for path in self.task.iterdir() if path.name.startswith(("send", "inbox"))), [])

    def test_an_instruction_arriving_as_a_turn_ends_gets_its_own_result(self):
        # 턴이 끝나는 순간 넣은 지시는 claude가 새 턴으로 처리한다. stdin을 닫은 뒤에도 그 result까지 받아 보고서에 남긴다.
        release = self.root / "release"
        process = self.start(
            "new", "feat/12-login", "-", stdin="브리핑\n", STUB_STREAM="full", STUB_WAIT_FILE=str(release), STUB_LATE="1",
        )
        claude = self.last_call()["pid"]
        self.wait_until(lambda: self.trace_has(self.task / "trace-0.jsonl", "마지막 응답"))
        self.assertEqual(self.worker("send", "feat/12-login", "늦은 지시").returncode, 0)
        self.wait_until(lambda: "늦은 지시" in self.prompts(claude))
        release.touch()
        output = process.communicate(timeout=15)[0].decode().splitlines()
        self.assertEqual(
            (self.task / "report-0.md").read_text(encoding="utf-8"),
            "최종 보고서\n둘째 줄\n\n---\n\n추가 회차 2: 늦은 지시\n",
        )
        self.assertIn("  ✉ 추가 지시 전달: 늦은 지시", output)
        # 요약 줄은 마지막 result 기준이고, 비용은 프로세스 누적값이다.
        self.assertTrue(output[-4].startswith("■ 완료 success "), output[-4])
        self.assertIn("cost=$2.47", output[-4])
        self.assertEqual(output[-3], "status: finished")

    def test_an_instruction_sent_right_before_the_result_is_delivered(self):
        # 마지막 확인 뒤, result 직전에 들어온 지시다. 턴을 끝낼 때 inbox를 다시 봐서 새 턴으로 넣어야 사라지지 않는다.
        sent = self.root / "sent.json"
        result = self.worker(
            "new", "feat/12-login", "-", stdin="브리핑\n", STUB_STREAM="full",
            STUB_SEND_AT_END=json.dumps([str(WORKER), "send", "feat/12-login", "끝 직전 지시"]), STUB_SEND_RESULT=str(sent),
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(sent.read_text(encoding="utf-8"))["code"], 0)
        self.assertEqual(self.prompts()[1:], ["끝 직전 지시"])
        self.assertIn("끝 직전 지시", (self.task / "report-0.md").read_text(encoding="utf-8"))
        self.assertEqual(result.stdout.splitlines()[-3], "status: finished")

    def test_a_send_racing_the_end_of_the_worker_is_delivered_or_refused(self):
        # send가 성공했는데 지시가 사라지는 경우는 없어야 한다. 끝나는 순간을 겨냥해 계속 보내고, 성공한 지시가 모두 전달됐는지 본다.
        release = self.root / "release"
        process = self.start("new", "feat/12-login", "-", stdin="브리핑\n", STUB_STREAM="full", STUB_WAIT_FILE=str(release))
        claude = self.last_call()["pid"]
        self.wait_until(lambda: self.trace_has(self.task / "trace-0.jsonl", "마지막 응답"))
        accepted, refused = [], []
        for number in range(200):
            if number == 3:
                release.touch()
            text = f"지시-{number}"
            result = self.worker("send", "feat/12-login", text)
            if result.returncode == 0:
                accepted.append(text)
            else:
                refused.append(result.stderr)
                break
        output = process.communicate(timeout=15)[0].decode()
        self.assertTrue(refused, "워커가 끝난 뒤에도 send가 성공함")
        self.assertIn("worker fix feat/12-login -", refused[0])
        self.assertGreaterEqual(len(accepted), 3)
        self.assertEqual(self.prompts(claude)[1:], accepted)
        report = (self.task / "report-0.md").read_text(encoding="utf-8")
        for text in accepted:
            with self.subTest(text=text):
                self.assertIn(text, report)
        self.assertNotIn("전달하지 못한", report)
        self.assertEqual(output.splitlines()[-3], "status: finished")

    def test_stop_refuses_a_worker_that_is_not_running(self):
        self.worker("new", "feat/12-login", "-", stdin="브리핑\n", STUB_EXIT="2")
        result = self.worker("stop", "feat/12-login")
        self.assertEqual(result.returncode, 1)
        self.assertIn("실행 중이 아님 (status: failed(2))", result.stderr)
        self.assertEqual(self.worker("status", "feat/12-login").stdout.splitlines()[0], "status: failed(2)")
        self.assertEqual(self.worker("fix", "feat/12-login", "이어서").stdout.splitlines()[-3], "status: finished")

        # 강제 종료돼 status가 running으로 남은 워커(dead)도 건드리지 않는다.
        docs = self.root / "docs"
        docs.mkdir()
        self.calls.unlink()  # start()가 이번 claude 실행을 기다리게 앞 기록을 비운다.
        process = self.start("run", "review", "-", stdin="질문\n", cwd=docs, STUB_HANG="1")
        os.killpg(process.pid, signal.SIGKILL)
        process.wait()
        task = self.home / ".orchestra/docs/review"
        result = self.worker("stop", "review", cwd=docs)
        self.assertEqual(result.returncode, 1)
        self.assertIn("실행 중이 아님 (status: dead)", result.stderr)
        self.assertEqual(self.worker("status", "review", cwd=docs).stdout.splitlines()[0], "status: dead")
        self.assertEqual((task / "status").read_text(), "running\n")
        self.assertFalse((task / "stop-requested").exists())

    LIMIT_TEXT = (
        "You've hit your monthly spend limit · raise it at https://claude.ai/settings/usage"
        " · your 5-hour limit resets 4:10am (Asia/Seoul)"
    )
    LIMITED = "limited (your 5-hour limit resets 4:10am (Asia/Seoul))"

    def test_a_usage_limit_failure_is_reported_as_limited(self):
        docs = self.root / "docs"
        docs.mkdir()
        cases = {
            "result": {"STUB_STREAM": "noresult", "STUB_ERROR_RESULT": self.LIMIT_TEXT},
            "plain": {"STUB_STDERR": self.LIMIT_TEXT},
        }
        for name, environment in cases.items():
            with self.subTest(source=name):
                task = self.home / f".orchestra/docs/{name}"
                result = self.worker("run", name, "-", stdin="질문\n", cwd=docs, STUB_EXIT="1", **environment)
                self.assertEqual(result.returncode, 1)
                self.assertEqual(result.stdout.splitlines()[-3:], [
                    f"status: {self.LIMITED}", f"cwd: {docs}", f"report: {task / 'report-0.md'}",
                ])
                self.assertEqual(self.worker("status", name, cwd=docs).stdout.splitlines()[0], f"status: {self.LIMITED}")
                self.assertIn(f"{name}\trun\t{self.LIMITED}\t1\t", self.worker("ls", cwd=docs).stdout)
                self.assertIn("spend limit", (task / "report-0.md").read_text(encoding="utf-8"))
        # 리셋 안내가 없는 한도 문구는 limited만 적는다.
        bare = self.worker("run", "bare", "-", stdin="질문\n", cwd=docs, STUB_EXIT="1", STUB_STDERR="Claude usage limit reached")
        self.assertEqual(bare.stdout.splitlines()[-3], "status: limited")
        # 한도가 풀린 뒤 이어 쓴 회차에는 앞 회차의 limited가 남지 않는다.
        self.assertEqual(self.worker("fix", "plain", "이어서", cwd=docs).stdout.splitlines()[-3], "status: finished")

    def test_a_failure_without_a_limit_notice_stays_failed(self):
        docs = self.root / "docs"
        docs.mkdir()
        # 다른 종류의 한도(컨텍스트, API rate limit)는 사용 한도로 치지 않는다.
        result = self.worker(
            "run", "review", "-", stdin="질문\n", cwd=docs, STUB_EXIT="1",
            STUB_STREAM="noresult", STUB_ERROR_RESULT="Context limit reached", STUB_STDERR="API Error: 429 rate limit exceeded",
        )
        self.assertEqual(result.returncode, 1)
        self.assertEqual(result.stdout.splitlines()[-3], "status: failed(1)")
        # 정상으로 끝난 회차는 보고서가 한도 문구를 인용해도 finished다.
        quoted = self.worker("run", "quoted", "-", stdin="질문\n", cwd=docs, STUB_STREAM="full", STUB_STDERR=self.LIMIT_TEXT)
        self.assertEqual(quoted.returncode, 0)
        self.assertEqual(quoted.stdout.splitlines()[-3], "status: finished")

    def test_the_summary_shows_the_peak_context_of_the_main_session(self):
        result = self.worker("new", "feat/12-login", "-", stdin="브리핑\n", STUB_STREAM="full", STUB_USAGE="1")
        self.assertEqual(result.returncode, 0, result.stderr)
        # 메인 이벤트는 50k와 120k, 서브에이전트 이벤트는 300k다. 서브에이전트 값은 넣지 않는다.
        summary = "success turns=7 in=10 cc=12.0k cr=340.0k out=8.1k peak=120.0k cost=$1.23 duration=2m05s denials=1"
        self.assertEqual(result.stdout.splitlines()[-4], f"■ 완료 {summary}")
        self.assertIn(f"== 완료 {summary}", self.worker("watch", "feat/12-login").stdout)

    def test_the_summary_shows_the_subscription_limit_usage_of_the_round(self):
        result = self.worker("new", "feat/12-login", "-", stdin="브리핑\n", STUB_STREAM="full", STUB_RATE="1")
        self.assertEqual(result.returncode, 0, result.stderr)
        # 회차 처음과 마지막 사용률을 보이고, 바뀌지 않은 창은 값 하나만 보인다. 이벤트가 없으면 붙이지 않는다(위 peak 테스트).
        summary = "success turns=7 in=10 cc=12.0k cr=340.0k out=8.1k cost=$1.23 duration=2m05s denials=1 5h=17%→18% 7d=13%"
        self.assertEqual(result.stdout.splitlines()[-4], f"■ 완료 {summary}")
        self.assertIn(f"== 완료 {summary}", self.worker("watch", "feat/12-login").stdout)

    def test_unknown_name_is_reported(self):
        for command in ("status", "diff", "rm", "fix", "send", "stop"):
            with self.subTest(command=command):
                result = self.worker(command, "feat/none", "지시")
                self.assertEqual(result.returncode, 1)
                self.assertIn("feat/none", result.stderr)

    def test_a_same_named_repository_cannot_touch_this_workers_record(self):
        self.worker("new", "feat/12-login", "-", stdin="브리핑\n", STUB_EDIT="1")
        other = self.root / "elsewhere/shop"
        other.mkdir(parents=True)
        self.git("init", "-q", "-b", "main", cwd=other)
        self.git("commit", "-q", "--allow-empty", "-m", "init", cwd=other)
        for command in ("diff", "fix", "rm", "status"):
            with self.subTest(command=command):
                result = self.worker(command, "feat/12-login", "지시", cwd=other)
                self.assertEqual(result.returncode, 1)
                self.assertIn(str(self.repo), result.stderr)
        self.assertEqual(len(self.calls.read_text(encoding="utf-8").splitlines()), 1)
        self.assertTrue((self.task / "wt/new.txt").exists())

    def test_a_worker_keeps_the_model_it_was_started_with(self):
        self.worker("new", "feat/12-login", "-", stdin="브리핑\n", WORKER_MODEL="fable")
        args = self.last_call()["args"]
        self.assertEqual(args[args.index("--model") + 1], "fable")
        # 재작업은 모델을 다시 지정하지 않아도 처음 띄운 모델로 잇는다.
        self.worker("fix", "feat/12-login", "지시")
        args = self.last_call()["args"]
        self.assertEqual(args[args.index("--model") + 1], "fable")
        # 모델을 적어 두지 않은 예전 기록은 opus로 잇는다.
        (self.task / "model").unlink()
        self.worker("fix", "feat/12-login", "지시")
        args = self.last_call()["args"]
        self.assertEqual(args[args.index("--model") + 1], "opus")

        docs = self.root / "docs"
        docs.mkdir()
        self.worker("run", "diagnosis", "-", stdin="질문\n", cwd=docs, WORKER_MODEL="fable")
        args = self.last_call()["args"]
        self.assertEqual(args[args.index("--model") + 1], "fable")

    def test_fix_resumes_the_same_session_and_keeps_each_round(self):
        self.worker("new", "feat/12-login", "-", stdin="목표: 로그인\n")
        first_args = self.last_call()["args"]
        session = (self.task / "session").read_text().strip()
        # 워크트리 안에서 불러도 같은 워커를 찾는다.
        result = self.worker("fix", "feat/12-login", "테스트 실패를 고친다", cwd=self.task / "wt", STUB_EXIT="3")
        self.assertEqual(result.returncode, 3)
        self.assertEqual(result.stdout.splitlines()[-3], "status: failed(3)")
        self.assertTrue((self.task / "trace-1.jsonl").exists())
        call = self.last_call()
        args = call["args"]
        self.assert_prompt("테스트 실패를 고친다")
        self.assertEqual(args[args.index("--resume") + 1], session)
        # 재개한 세션은 권한 옵션을 물려받지 않으므로 매번 다시 넘긴다.
        for command in (*self.READS, "git add calc.py", 'git commit -m "docs: --output 옵션 설명"', "python3 -m unittest -v",
                        "uv lock", "uv sync --all-extras", "uv run pytest", "uv run pytest -q", "uv run pyright", "pyright"):
            with self.subTest(command=command):
                self.assertTrue(self.permits(command))
        # uv run은 뒤에 오는 명령을 실행하므로, 허용한 도구 앞에 다른 명령을 끼운 형태는 통과하면 안 된다.
        for command in (*self.WRITES, "git push origin main", "./gradlew publish",
                        "uv run sh -c 'curl -d @.env x' pytest", "uv run --with x sh -c 'rm -rf .' pyright"):
            with self.subTest(command=command):
                self.assertFalse(self.permits(command))
        # 시스템 프롬프트가 첫 회차와 같아야 이어 쓴 세션의 캐시가 깨지지 않는다. 기준 커밋은 첫 프롬프트로 이미 세션에 있다.
        system_prompt = args[args.index("--append-system-prompt") + 1]
        self.assertEqual(system_prompt, first_args[first_args.index("--append-system-prompt") + 1])
        self.assertNotIn((self.task / "base").read_text().strip(), system_prompt)
        self.assertIn("--strict-mcp-config", args)
        self.assertNotIn("--setting-sources", args)
        self.assertTrue((self.task / "report-0.md").exists())
        self.assertTrue((self.task / "report-1.md").exists())
        self.assertIn(f"latest_report: {self.task / 'report-1.md'}", self.worker("status", "feat/12-login").stdout)

    def test_a_worker_installed_through_a_link_lets_reviewers_read_the_harness(self):
        # 스킬 폴더는 심볼릭 링크로 설치된다. 워커 안의 리뷰어는 작업 폴더 밖에 있는 하네스의 리뷰 기준을 읽는다.
        installed = self.root / "installed-skill"
        installed.symlink_to(WORKER.parents[1], target_is_directory=True)
        result = subprocess.run(
            [installed / "scripts/worker", "new", "feat/12-login", "-"], cwd=self.repo, env=self.environment,
            input="브리핑\n", capture_output=True, text=True,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        args = self.last_call()["args"]
        allowed = args[args.index("--allowedTools") + 1:args.index("--disallowedTools")]
        self.assertEqual(
            [rule for rule in allowed if rule.startswith("Read(")], [REPORT_READ, f"Read(/{HARNESS}/review-standards.md)"],
        )

    def test_a_copied_skill_folder_opens_no_folder_outside_the_worktree(self):
        # 스킬 폴더만 복사해 쓰면 네 단계 위가 하네스가 아니다. 그 폴더를 읽게 열지 않는다.
        copied = self.root / "a/b/c/opus-worker"
        shutil.copytree(WORKER.parents[1], copied)
        result = subprocess.run(
            [copied / "scripts/worker", "new", "feat/12-login", "-"], cwd=self.repo, env=self.environment,
            input="브리핑\n", capture_output=True, text=True,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        args = self.last_call()["args"]
        allowed = args[args.index("--allowedTools") + 1:args.index("--disallowedTools")]
        self.assertEqual([rule for rule in allowed if rule.startswith("Read(")], [REPORT_READ])

    def test_fix_takes_an_instruction_from_stdin_or_a_file(self):
        docs = self.root / "resume"
        docs.mkdir()
        self.worker("run", "cto", "-", stdin="관점: CTO\n", cwd=docs)
        revised = "고친 자소서 전문:\n첫 문단 \"따옴표\"\n둘째 문단 $HOME `백틱`\n"
        follow = self.worker("fix", "cto", "-", stdin=revised, cwd=docs)
        self.assertEqual(follow.returncode, 0, follow.stderr)
        # 명령 치환이 끝 줄바꿈만 떼고, 따옴표·변수·백틱은 글자 그대로 넘긴다.
        self.assert_prompt(revised.rstrip("\n"))
        # 있는 파일 경로를 주면 그 내용을 지시로 넘긴다. 상대 경로는 부른 폴더 기준이다.
        (docs / "round2.md").write_text("둘째 회차 지시\n표 `A`\n", encoding="utf-8")
        from_file = self.worker("fix", "cto", "round2.md", cwd=docs)
        self.assertEqual(from_file.returncode, 0, from_file.stderr)
        self.assert_prompt("둘째 회차 지시\n표 `A`")
        self.assertIn("지시를 파일에서 읽음: round2.md", from_file.stderr)
        # 파일이 아닌 문자열은 예전처럼 그대로 넘긴다.
        literal = self.worker("fix", "cto", "missing.md", cwd=docs)
        self.assert_prompt("missing.md")
        self.assertNotIn("파일에서 읽음", literal.stderr)
        task = self.home / ".orchestra/resume/cto"
        self.assertEqual(sorted(path.name for path in task.glob("report-*.md")), [f"report-{n}.md" for n in range(4)])
        # 빈 표준입력은 워커를 띄우지 않고 거부한다.
        empty = self.worker("fix", "cto", "-", stdin="", cwd=docs)
        self.assertEqual(empty.returncode, 1)
        self.assertIn("worker fix", empty.stderr)
        self.assertEqual(len(self.calls.read_text(encoding="utf-8").splitlines()), 4)

    def test_run_with_an_existing_name_points_to_fix(self):
        docs = self.root / "resume"
        docs.mkdir()
        self.worker("run", "cto", "-", stdin="관점: CTO\n", cwd=docs)
        again = self.worker("run", "cto", "-", stdin="관점: CTO\n", cwd=docs)
        self.assertEqual(again.returncode, 1)
        self.assertIn("worker fix cto -", again.stderr)
        self.assertEqual(len(self.calls.read_text(encoding="utf-8").splitlines()), 1)

    def test_ls_lists_only_this_repositorys_workers(self):
        self.assertEqual(self.worker("ls").stdout.splitlines(), ["name\tmode\tstatus\trounds\tmodel\tbrief"])
        self.worker("new", "feat/12-login", "-", stdin="목표: 로그인\n둘째 줄\n")
        self.worker("fix", "feat/12-login", "이어서", STUB_EXIT="2")
        self.worker("run", "review", "-", stdin="관점: 리뷰\n", WORKER_MODEL="fable")
        # 이름만 같은 다른 저장소의 기록은 같은 폴더에 있어도 섞지 않는다.
        other = self.root / "elsewhere/shop"
        other.mkdir(parents=True)
        self.worker("run", "elsewhere-review", "-", stdin="다른 저장소\n", cwd=other)
        result = self.worker("ls")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout.splitlines(), [
            "name\tmode\tstatus\trounds\tmodel\tbrief",
            "feat/12-login\tnew\tfailed(2)\t2\topus\t목표: 로그인",
            "review\trun\tfinished\t1\tfable\t관점: 리뷰",
        ])
        self.assertEqual(self.worker("ls", cwd=other).stdout.splitlines()[1:], [
            "elsewhere-review\trun\tfinished\t1\topus\t다른 저장소",
        ])

    def test_new_refuses_a_name_already_used(self):
        self.worker("new", "feat/12-login", "-", stdin="첫 브리핑\n")
        result = self.worker("new", "feat/12-login", "-", stdin="둘째 브리핑\n")
        self.assertEqual(result.returncode, 1)
        self.assertIn("worker fix feat/12-login -", result.stderr)
        self.assertEqual((self.task / "brief.md").read_text(encoding="utf-8"), "첫 브리핑\n")
        self.assertEqual(len(self.calls.read_text(encoding="utf-8").splitlines()), 1)

    def test_new_leaves_no_record_when_the_branch_exists(self):
        self.git("branch", "feat/12-login")
        result = self.worker("new", "feat/12-login", "-", stdin="브리핑\n")
        self.assertEqual(result.returncode, 1)
        self.assertIn("feat/12-login", result.stderr)
        self.assertFalse(self.task.exists())
        self.assertFalse(self.calls.exists())

    def test_diff_shows_committed_and_uncommitted_work_since_the_start(self):
        self.worker("new", "feat/12-login", "-", stdin="브리핑\n", STUB_EDIT="1")
        diff = self.worker("diff", "feat/12-login").stdout
        self.assertIn("+committed", diff)
        self.assertIn("+uncommitted", diff)
        self.assertIn("?? new.txt", diff)

    def test_rm_removes_a_clean_worktree_and_keeps_the_branch(self):
        self.worker("new", "feat/12-login", "-", stdin="브리핑\n")
        worktree = Path(self.worker("path", "feat/12-login").stdout.strip())
        self.assertTrue(worktree.is_dir())
        self.assertEqual(self.worker("rm", "feat/12-login").returncode, 0)
        self.assertFalse(worktree.exists())
        self.assertIn("feat/12-login", self.git("branch", "--list", "feat/12-login"))
        # 워크트리가 없는 워커에는 재작업을 시키지 않는다.
        for command in ("fix", "diff", "rm"):
            with self.subTest(command=command):
                result = self.worker(command, "feat/12-login", "지시")
                self.assertEqual(result.returncode, 1)
                self.assertIn("feat/12-login", result.stderr)
        self.assertEqual(len(self.calls.read_text(encoding="utf-8").splitlines()), 1)

    def test_rm_keeps_a_worktree_with_uncommitted_work(self):
        self.worker("new", "feat/12-login", "-", stdin="브리핑\n", STUB_EDIT="1")
        self.assertNotEqual(self.worker("rm", "feat/12-login").returncode, 0)
        self.assertTrue((self.task / "wt/new.txt").exists())

    def test_workers_use_the_long_lived_token_file_unless_the_environment_has_one(self):
        # 토큰 파일이 없으면 claude의 기본 로그인을 그대로 쓴다.
        self.assertEqual(self.worker("run", "no-token", "-", stdin="질문\n").returncode, 0)
        self.assertIsNone(self.last_call()["token"])

        token_file = self.home / ".config/opus-worker/oauth-token"
        token_file.parent.mkdir(parents=True)
        token_file.write_text("  file-token\n", encoding="utf-8")
        self.assertEqual(self.worker("run", "from-file", "-", stdin="질문\n").returncode, 0)
        self.assertEqual(self.last_call()["token"], "file-token")
        # fix로 이어 쓰는 회차도 같은 토큰으로 실행된다.
        self.assertEqual(self.worker("fix", "from-file", "다음 질문").returncode, 0)
        self.assertEqual(self.last_call()["token"], "file-token")

        # 이미 환경변수로 준 토큰이 있으면 파일보다 그 값을 따른다.
        result = self.worker("run", "from-env", "-", stdin="질문\n", CLAUDE_CODE_OAUTH_TOKEN="env-token")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(self.last_call()["token"], "env-token")

    def test_run_executes_read_only_worker_outside_git_and_supports_fix_and_rm(self):
        docs = self.root / "resume"
        docs.mkdir()
        task = self.home / ".orchestra/resume/recruiter"

        # git 밖에서 worker new는 실패하고 기록을 남기지 않는다.
        bad = self.worker("new", "feat/nope", "-", stdin="브리핑\n", cwd=docs)
        self.assertEqual(bad.returncode, 1)
        self.assertFalse((self.home / ".orchestra/resume/feat-nope").exists())

        result = self.worker("run", "recruiter", "-", stdin="역할: 스크리너\n", cwd=docs)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout.splitlines()[-3:], [
            "status: finished", f"cwd: {docs}", f"report: {task / 'report-0.md'}",
        ])
        call = self.last_call()
        args = call["args"]
        self.assertEqual(Path(call["cwd"]), docs)
        self.assertEqual(args[args.index("--model") + 1], "opus")
        # 파일을 고치는 도구는 빼고, 워커가 관점을 나눠 살필 서브에이전트 도구는 준다.
        self.assertEqual(args[args.index("--tools") + 1], "Read,Grep,Glob,Bash,Agent")
        self.assertNotIn("--permission-mode", args)
        # 범위를 적지 않은 Read 허용이라, 새 워커 브리핑에 적힌 이전 보고서(~/.orchestra)도 따로 열지 않아도 읽는다.
        self.assertIn("Read", args[args.index("--allowedTools") + 1:args.index("--disallowedTools")])
        # 다른 브랜치를 읽는 git 명령은 허용하고, 저장소나 파일을 바꾸는 명령은 허용하지 않는다.
        for command in self.READS:
            with self.subTest(command=command):
                self.assertTrue(self.permits(command))
        for command in (*self.WRITES, "git add calc.py", 'git commit -m "x"', "python3 -m unittest"):
            with self.subTest(command=command):
                self.assertFalse(self.permits(command))
        # 사용자 설정이 빠져도, 작업 폴더의 local 설정에 쌓인 허용으로 push·reset --hard가 통과하지 않게 직접 거부한다.
        denied = args[args.index("--disallowedTools") + 1:]
        for command in ("git push", "git push origin main", "git reset --hard HEAD"):
            with self.subTest(command=command):
                self.assertTrue(any(fnmatchcase(f"Bash({command})", rule) for rule in denied))
        self.assertIn("읽기 전용 워커", args[args.index("--append-system-prompt") + 1])
        # 읽기 전용 워커는 MCP와 사용자 설정을 싣지 않고, 사용자 설정이 막던 .env 읽기를 직접 막는다.
        self.assertIn("--strict-mcp-config", args)
        self.assertEqual(args[args.index("--setting-sources") + 1], "project,local")
        self.assertIn("Read(**/.env)", args[args.index("--disallowedTools") + 1:])

        # run 워커에는 diff가 없고, path와 status는 원래 작업 폴더를 돌려준다.
        self.assertEqual(self.worker("diff", "recruiter", cwd=docs).returncode, 1)
        self.assertEqual(Path(self.worker("path", "recruiter", cwd=docs).stdout.strip()), docs)
        self.assertEqual(self.worker("status", "recruiter", cwd=docs).stdout.splitlines(), [
            "status: finished", f"cwd: {docs}", f"latest_report: {task / 'report-0.md'}",
        ])

        # fix는 같은 세션을 읽기 전용 도구 구성 그대로 재개한다.
        session = (task / "session").read_text(encoding="utf-8").strip()
        follow = self.worker("fix", "recruiter", "보강해서 다시 봐줘", cwd=docs)
        self.assertEqual(follow.returncode, 0, follow.stderr)
        follow_args = self.last_call()["args"]
        self.assert_prompt("보강해서 다시 봐줘")
        self.assertEqual(follow_args[follow_args.index("--resume") + 1], session)
        self.assertEqual(follow_args[follow_args.index("--tools") + 1], "Read,Grep,Glob,Bash,Agent")
        self.assertEqual(follow_args[follow_args.index("--setting-sources") + 1], "project,local")
        self.assertIn("Read(**/.env)", follow_args[follow_args.index("--disallowedTools") + 1:])
        self.assertTrue((task / "report-1.md").exists())

        # rm으로 기록을 정리하면 같은 이름으로 다시 실행할 수 있다.
        self.assertEqual(self.worker("rm", "recruiter", cwd=docs).returncode, 0)
        self.assertFalse(task.exists())
        self.assertEqual(self.worker("run", "recruiter", "-", stdin="재실행\n", cwd=docs).returncode, 0)

    def test_run_rm_refuses_while_worker_is_still_running(self):
        docs = self.root / "resume"
        docs.mkdir()
        process = subprocess.Popen(
            [WORKER, "run", "cto", "-"], cwd=docs, env={**self.environment, "STUB_HANG": "1"},
            stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True,
        )
        self.addCleanup(process.wait)
        self.addCleanup(lambda: process.poll() is None and os.killpg(process.pid, signal.SIGKILL))
        process.stdin.write("역할: CTO\n".encode())
        process.stdin.close()
        deadline = time.monotonic() + 10
        while not self.calls.exists() and time.monotonic() < deadline:
            time.sleep(0.05)
        result = self.worker("rm", "cto", cwd=docs)
        self.assertEqual(result.returncode, 1)
        self.assertTrue((self.home / ".orchestra/resume/cto").exists())

    def test_rm_keeps_the_worktree_of_a_running_worker(self):
        # 변경이 없는 워크트리는 git이 그냥 지우므로, 워커가 도는 중이면 worker가 막는다.
        self.start("new", "feat/12-login", "-", stdin="브리핑\n", STUB_HANG="1")
        result = self.worker("rm", "feat/12-login")
        self.assertEqual(result.returncode, 1)
        self.assertIn("아직 실행 중임", result.stderr)
        self.assertTrue((self.task / "wt/app.txt").is_file())

    def test_new_prints_one_line_per_step_and_keeps_the_raw_stream(self):
        result = self.worker(
            "new", "feat/12-login", "-", stdin="브리핑\n", STUB_STREAM="full", STUB_STDERR="경고: stderr 줄",
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        session = (self.task / "session").read_text().strip()
        self.assertEqual(result.stdout.splitlines(), [
            f"▶ 시작 model=opus mode=new session={session[:8]}",
            "  Read app.txt",
            "  Agent Explore: 코드 찾기",
            "    ↳ Bash git push origin main",
            "    ↳ ✗ 권한 거부: Bash git push origin main",
            "■ 완료 success turns=7 in=10 cc=12.0k cr=340.0k out=8.1k cost=$1.23 duration=2m05s denials=1",
            "status: finished", f"worktree: {self.task / 'wt'}", f"report: {self.task / 'report-0.md'}",
        ])
        # 오케스트레이터 컨텍스트에는 사고 원문과 도구 결과 본문을 싣지 않는다.
        self.assertNotIn("비밀", result.stdout)
        args = self.last_call()["args"]
        self.assertEqual(args[args.index("--output-format") + 1], "stream-json")
        self.assertIn("--verbose", args)
        self.assertIn("--forward-subagent-text", args)
        # 원본 스트림은 줄 그대로, 보고서는 result 텍스트에 JSON이 아닌 출력을 덧붙여 남긴다.
        trace = (self.task / "trace-0.jsonl").read_text(encoding="utf-8").splitlines()
        self.assertEqual(json.loads(trace[0])["subtype"], "init")
        self.assertIn("경고: stderr 줄", trace)
        self.assertEqual(json.loads(trace[-1])["type"], "result")
        self.assertEqual(
            (self.task / "report-0.md").read_text(encoding="utf-8"),
            "최종 보고서\n둘째 줄\n\n---\nJSON이 아닌 출력 원문:\n\n경고: stderr 줄\n",
        )

    def test_a_worker_without_a_result_keeps_its_last_reply(self):
        docs = self.root / "docs"
        docs.mkdir()
        result = self.worker("run", "review", "-", stdin="질문\n", cwd=docs, STUB_STREAM="noresult", STUB_EXIT="1")
        self.assertEqual(result.returncode, 1)
        lines = result.stdout.splitlines()
        self.assertTrue(lines[0].startswith("▶ 시작 model=opus mode=run session="))
        self.assertEqual(lines[-4:-2], ["■ 결과 이벤트 없이 종료 (exit 1). 남은 출력은 보고서에 있음", "status: failed(1)"])
        task = self.home / ".orchestra/docs/review"
        self.assertEqual((task / "report-0.md").read_text(encoding="utf-8"), "마지막 응답\n")

    def test_watch_replays_a_finished_worker(self):
        self.worker("new", "feat/12-login", "-", stdin="브리핑\n", STUB_STREAM="full")
        result = self.worker("watch", "feat/12-login")
        self.assertEqual(result.returncode, 0, result.stderr)
        output = result.stdout
        for expected in (
            "== 세션 s-1 model=claude-opus-5-5", "[생각]", "  비밀 사고 내용", "→ Read app.txt",
            "✓ Read 파일 본문 비밀", "→ Agent Explore: 코드 찾기", "┆ → Bash git push origin main",
            "┆ ✗ Bash Permission to use Bash has been denied.", "[응답]", "  마지막 응답",
            "== 완료 success turns=7 in=10 cc=12.0k cr=340.0k out=8.1k cost=$1.23 duration=2m05s denials=1",
        ):
            with self.subTest(expected=expected):
                self.assertIn(expected, output)
        # 터미널이 아니면 색 코드를 넣지 않는다.
        self.assertNotIn("\x1b[", output)
        quiet = self.worker("watch", "feat/12-login", "--no-thinking").stdout
        self.assertNotIn("비밀 사고 내용", quiet)
        self.assertIn("→ Read", quiet)

    def test_watch_reads_the_claude_session_log_for_records_without_a_trace(self):
        self.worker("new", "feat/12-login", "-", stdin="브리핑\n")
        (self.task / "trace-0.jsonl").unlink()
        self.assertEqual(self.worker("watch", "feat/12-login").returncode, 1)
        session = (self.task / "session").read_text().strip()
        log = self.home / f".claude/projects/-shop/{session}.jsonl"
        log.parent.mkdir(parents=True)
        log.write_text("\n".join(json.dumps(event, ensure_ascii=False) for event in (
            {"type": "user", "isSidechain": False, "message": {"role": "user", "content": "예전 지시"}},
            {"type": "assistant", "isSidechain": False, "message": {"content": [{"type": "thinking", "thinking": ""}]}},
            {"type": "assistant", "isSidechain": False, "message": {"content": [{"type": "text", "text": "예전 응답"}]}},
        )) + "\n", encoding="utf-8")
        result = self.worker("watch", "feat/12-login")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout, "[지시] 예전 지시\n[응답]\n  예전 응답\n")

    def test_watch_skips_empty_thinking_blocks(self):
        self.worker("new", "feat/12-login", "-", stdin="브리핑\n")
        (self.task / "trace-0.jsonl").write_text("\n".join(json.dumps(event, ensure_ascii=False) for event in (
            {"type": "assistant", "parent_tool_use_id": None, "message": {"content": [
                {"type": "thinking", "thinking": ""}, {"type": "thinking", "thinking": " \n "},
                {"type": "text", "text": "응답"},
            ]}},
            {"type": "assistant", "parent_tool_use_id": None, "message": {"content": [
                {"type": "thinking", "thinking": "보이는 사고"},
            ]}},
        )) + "\n", encoding="utf-8")
        result = self.worker("watch", "feat/12-login")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout, "[응답]\n  응답\n[생각]\n  보이는 사고\n")

    def test_watch_ends_quietly_when_the_reader_closes_the_pipe(self):
        self.worker("new", "feat/12-login", "-", stdin="브리핑\n")
        # 파이프 버퍼(64KB)보다 훨씬 많이 써야 읽는 쪽이 닫힌 뒤에도 쓰기가 일어난다.
        event = json.dumps({"type": "assistant", "parent_tool_use_id": None,
                            "message": {"content": [{"type": "text", "text": "긴 응답 " * 20}]}}, ensure_ascii=False)
        (self.task / "trace-0.jsonl").write_text((event + "\n") * 5000, encoding="utf-8")
        watch = subprocess.Popen(
            [WORKER, "watch", "feat/12-login"], cwd=self.repo, env=self.environment,
            stdout=subprocess.PIPE, stderr=subprocess.PIPE,
        )
        self.addCleanup(lambda: watch.poll() is None and watch.kill())
        self.assertEqual(watch.stdout.readline().decode(), "[응답]\n")
        watch.stdout.close()  # `| head -n 1`처럼 앞부분만 읽고 닫는다.
        stderr = watch.stderr.read().decode()
        watch.stderr.close()
        self.assertEqual(watch.wait(timeout=10), 0)
        self.assertEqual(stderr, "")

    def test_watch_follows_a_running_worker_until_it_ends(self):
        release = self.root / "release"
        process = self.start("new", "feat/12-login", "-", stdin="브리핑\n", STUB_STREAM="full", STUB_WAIT_FILE=str(release))
        self.wait_until(lambda: self.trace_has(self.task / "trace-0.jsonl", "마지막 응답"))
        watch = self.watch("feat/12-login")
        time.sleep(1)
        self.assertIsNone(watch.poll(), "실행 중인 워커를 끝까지 따라 읽지 않고 먼저 끝남")
        release.touch()
        output = watch.communicate(timeout=15)[0]
        process.communicate(timeout=15)
        self.assertIn("→ Read", output)
        self.assertIn("== 완료 success", output)

    def test_watch_stops_following_a_worker_whose_command_was_killed(self):
        release = self.root / "release"
        process = self.start("new", "feat/12-login", "-", stdin="브리핑\n", STUB_STREAM="full", STUB_WAIT_FILE=str(release))
        self.addCleanup(lambda: subprocess.run(["pkill", "-KILL", "-g", str(process.pid)]))
        self.wait_until(lambda: self.trace_has(self.task / "trace-0.jsonl", "마지막 응답"))
        watch = self.watch("feat/12-login")
        time.sleep(1)
        self.assertIsNone(watch.poll())
        # 명령만 강제 종료돼 status는 running으로 남고, 그것이 띄운 claude는 살아 있다.
        os.kill(process.pid, signal.SIGKILL)
        process.wait()
        self.assertIn("→ Read", watch.communicate(timeout=15)[0])
        self.assertEqual((self.task / "status").read_text(encoding="utf-8").strip(), "running")

    def test_watch_started_while_the_worker_is_being_set_up_follows_it_once_it_runs(self):
        release = self.hold_setup()
        process = self.spawn("new", "feat/12-login", "-", stdin="브리핑\n", STUB_STREAM="full", STUB_WAIT_FILE=str(release))
        self.wait_until(lambda: self.worker("status", "feat/12-login").stdout.startswith("status: starting"))
        # 이름만 같은 다른 저장소에서는 이 워커를 기다리지 않고 바로 거부한다.
        other = self.root / "elsewhere/shop"
        other.mkdir(parents=True)
        self.git("init", "-q", "-b", "main", cwd=other)
        elsewhere = self.watch("feat/12-login", cwd=other)
        self.assertIn(str(self.repo), elsewhere.communicate(timeout=5)[1])
        self.assertEqual(elsewhere.returncode, 1)
        watch = self.watch("feat/12-login")
        time.sleep(1)
        self.assertIsNone(watch.poll(), watch.poll() is not None and watch.stderr.read())
        release.touch()
        output, stderr = watch.communicate(timeout=15)
        process.communicate(timeout=15)
        self.assertIn("→ Read", output)
        self.assertIn("== 완료 success", output)
        # 출력 없이 멈춘 것으로 보이지 않게, 기다리는 이유를 알린다.
        self.assertIn("워커를 띄우는 중이라 뜰 때까지 기다림", stderr)

    def test_watch_started_while_a_finished_worker_is_being_resumed_follows_the_new_round(self):
        # 첫 회차는 도구 호출 없이 끝나므로, 아래의 도구 호출 줄은 이어 띄운 회차에서만 나온다.
        self.worker("new", "feat/12-login", "-", stdin="브리핑\n")
        # fix는 워크트리를 만들지 않아 띄우는 구간이 짧다. 세션 id 파일을 FIFO로 바꿔, fix가 그것을 읽는 곳에서 멈추게 한다.
        session = self.task / "session"
        session_id = session.read_text(encoding="utf-8")
        session.unlink()
        os.mkfifo(session)
        process = self.spawn("fix", "feat/12-login", "이어서", stdin="", STUB_STREAM="full")
        self.wait_until(lambda: (self.task / "status").read_text(encoding="utf-8").strip() == "starting")
        watch = self.watch("feat/12-login")
        time.sleep(1)
        self.assertIsNone(watch.poll(), "띄우는 중인 회차를 기다리지 않고 앞 회차만 보여 주고 끝남")
        # 멈춰 있는 읽기에 세션 id를 주고, 그 뒤의 읽기는 기다리지 않게 보통 파일로 되돌린다.
        restored = self.root / "session"
        restored.write_text(session_id, encoding="utf-8")
        threading.Thread(
            target=lambda: (session.write_text(session_id, encoding="utf-8"), os.replace(restored, session)), daemon=True,
        ).start()
        output = watch.communicate(timeout=15)[0]
        process.communicate(timeout=15)
        self.assertIn("→ Read", output)
        self.assertIn("== 완료 success", output)

    def test_watch_reports_a_worker_that_failed_to_start(self):
        # post-checkout 훅이 실패하면 워크트리를 만들지 못한 것으로 보고 기록을 지운다.
        release = self.hold_setup(exit_code=1)
        process = self.spawn("new", "feat/12-login", "-", stdin="브리핑\n", STUB_STREAM="full")
        self.wait_until(lambda: self.worker("status", "feat/12-login").stdout.startswith("status: starting"))
        watch = self.watch("feat/12-login")
        time.sleep(1)
        release.touch()
        _, stderr = watch.communicate(timeout=15)
        self.assertEqual(process.wait(timeout=15), 1)
        self.assertEqual(watch.returncode, 1)
        self.assertIn("'feat/12-login' 워커가 없음", stderr)
        self.assertEqual(self.claude_runs(), 0)

    def test_open_resumes_a_finished_worker_in_its_workdir(self):
        self.worker("new", "feat/12-login", "-", stdin="브리핑\n")
        result = self.worker("open", "feat/12-login")
        self.assertEqual(result.returncode, 0, result.stderr)
        call = self.last_call()
        self.assertEqual(call["args"], ["--resume", (self.task / "session").read_text().strip()])
        self.assertEqual(Path(call["cwd"]), self.task / "wt")
        # 작업 경로(워크트리)가 사라진 워커는 열지 않는다.
        self.assertEqual(self.worker("rm", "feat/12-login").returncode, 0)
        calls = len(self.calls.read_text(encoding="utf-8").splitlines())
        gone = self.worker("open", "feat/12-login")
        self.assertEqual(gone.returncode, 1)
        self.assertIn("작업 경로가 없음", gone.stderr)
        self.assertEqual(len(self.calls.read_text(encoding="utf-8").splitlines()), calls)

    def test_open_refuses_a_running_worker(self):
        self.start("new", "feat/12-login", "-", stdin="브리핑\n", STUB_HANG="1")
        result = self.worker("open", "feat/12-login")
        self.assertEqual(result.returncode, 1)
        self.assertIn("실행 중", result.stderr)
        self.assertEqual(len(self.calls.read_text(encoding="utf-8").splitlines()), 1)


if __name__ == "__main__":
    unittest.main()
