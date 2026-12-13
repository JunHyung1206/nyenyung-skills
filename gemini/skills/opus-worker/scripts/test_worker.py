from fnmatch import fnmatchcase
import json
import os
from pathlib import Path
import shutil
import signal
import subprocess
import tempfile
import time
import unittest

WORKER = Path(__file__).resolve().parent / "worker"
HARNESS = WORKER.parents[4]

# claude 대신 실행된다. 받은 인자를 기록하고, 워커처럼 커밋 하나와 커밋하지 않은 변경을 남긴다.
# STUB_STREAM이 있으면 실측한 stream-json 형식의 이벤트를 낸다(full: result까지, noresult: result 없이).
# STUB_USAGE=1이면 메인·서브에이전트 assistant 이벤트에 usage를 싣고, STUB_ERROR_RESULT는 그 문구로 실패한 result를 낸다.
STUB = """#!/usr/bin/env python3
import json, os, subprocess, sys, time
calls = os.environ["STUB_CALLS"]
with open(calls, "a", encoding="utf-8") as file:
    file.write(json.dumps({"args": sys.argv[1:], "cwd": os.getcwd(), "pid": os.getpid(),
                           "token": os.environ.get("CLAUDE_CODE_OAUTH_TOKEN")}) + "\\n")
if os.environ.get("STUB_TRAP") == "1":
    import signal
    def on_term(signum, frame):
        sys.stderr.write("종료 직전 오류\\n")
        sys.stderr.flush()
        sys.exit(1)
    signal.signal(signal.SIGTERM, on_term)
stream = os.environ.get("STUB_STREAM")
def emit(event):
    print(json.dumps(event, ensure_ascii=False), flush=True)
def message(parent, *content):
    return {"parent_tool_use_id": parent, "message": {"content": list(content)}}
if stream:
    cwd = os.getcwd()
    emit({"type": "system", "subtype": "init", "model": "claude-opus-5-5", "session_id": "s-1", "cwd": cwd,
          "tools": [], "mcp_servers": []})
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
while os.environ.get("STUB_WAIT_FILE") and not os.path.exists(os.environ["STUB_WAIT_FILE"]):
    time.sleep(0.05)
if os.environ.get("STUB_HANG") == "1":
    time.sleep(60)
if stream == "full":
    emit({"type": "result", "subtype": "success", "is_error": False, "result": "최종 보고서\\n둘째 줄",
          "num_turns": 7, "duration_ms": 125000, "total_cost_usd": 1.234,
          "usage": {"input_tokens": 10, "cache_creation_input_tokens": 12000, "cache_read_input_tokens": 340000,
                    "output_tokens": 8100},
          "permission_denials": [{"tool_name": "Bash"}]})
if os.environ.get("STUB_ERROR_RESULT"):
    emit({"type": "result", "subtype": "success", "is_error": True, "result": os.environ["STUB_ERROR_RESULT"],
          "num_turns": 1, "duration_ms": 900, "total_cost_usd": 0, "usage": {}})
if os.environ.get("STUB_EDIT") == "1":
    with open("app.txt", "a", encoding="utf-8") as file:
        file.write("committed\\n")
    subprocess.run(["git", "commit", "-qam", "work"], check=True)
    with open("app.txt", "a", encoding="utf-8") as file:
        file.write("uncommitted\\n")
    open("new.txt", "w").close()
sys.exit(int(os.environ.get("STUB_EXIT", "0")))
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
        self.environment = {
            **os.environ,
            "HOME": str(self.home),
            "PATH": f"{bin_dir}{os.pathsep}{os.environ['PATH']}",
            "STUB_CALLS": str(self.calls),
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

    def start(self, *args, stdin, cwd=None, **environment):
        """worker를 백그라운드로 띄우고 claude가 실행될 때까지 기다린다."""
        process = subprocess.Popen(
            [WORKER, *args], cwd=cwd or self.repo, env={**self.environment, **environment},
            stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, start_new_session=True,
        )
        self.addCleanup(process.wait)
        self.addCleanup(lambda: process.poll() is None and os.killpg(process.pid, signal.SIGKILL))
        self.addCleanup(lambda: process.stdout.close())
        process.stdin.write(stdin.encode())
        process.stdin.close()
        process.stdin = None  # Python 3.9의 communicate()가 이미 닫힌 stdin을 flush하다 실패하지 않게 비운다.
        self.wait_until(self.calls.exists)
        return process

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
        self.assertEqual(args[:2], ["-p", f"이 작업의 기준 커밋은 {base}이다.\n\n목표: 로그인"])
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
        process = subprocess.Popen(
            [WORKER, "new", "feat/12-login", "-"], cwd=self.repo, env={**self.environment, "STUB_HANG": "1"},
            stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True,
        )
        self.addCleanup(process.wait)
        self.addCleanup(lambda: process.poll() is None and os.killpg(process.pid, signal.SIGKILL))
        process.stdin.write("브리핑\n".encode())
        process.stdin.close()
        deadline = time.monotonic() + 10
        while not self.calls.exists() and time.monotonic() < deadline:
            time.sleep(0.05)
        self.assertEqual(self.worker("status", "feat/12-login").stdout.splitlines()[0], "status: running")
        # ps가 좀비(Z) 상태를 보고하면 살아 있는 프로세스로 치지 않는다.
        ps_stub = self.root / "bin/ps"
        ps_stub.write_text("#!/usr/bin/env bash\necho ' Z+'\n", encoding="utf-8")
        ps_stub.chmod(0o755)
        self.assertEqual(self.worker("status", "feat/12-login").stdout.splitlines()[0], "status: dead")
        # macOS 샌드박스처럼 setuid ps 실행이 막혀도(exit 126) 살아 있는 워커는 running으로 본다.
        ps_stub.write_text("#!/usr/bin/env bash\nexit 126\n", encoding="utf-8")
        self.assertEqual(self.worker("status", "feat/12-login").stdout.splitlines()[0], "status: running")
        os.killpg(process.pid, signal.SIGKILL)
        process.wait()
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
        stop = self.worker("stop", "feat/12-login")
        self.assertEqual(stop.returncode, 0, stop.stderr)
        self.assertEqual(stop.stdout.splitlines(), ["status: stopped"])
        # stop이 돌아왔을 때는 claude까지 끝나 있다.
        with self.assertRaises(ProcessLookupError):
            os.kill(claude, 0)
        output = process.communicate(timeout=15)[0].decode()
        self.assertEqual(output.splitlines()[-3:], [
            "status: stopped", f"worktree: {self.task / 'wt'}", f"report: {self.task / 'report-0.md'}",
        ])
        self.assertEqual(self.worker("status", "feat/12-login").stdout.splitlines()[0], "status: stopped")
        self.assertIn("feat/12-login\tnew\tstopped\t1\t", self.worker("ls").stdout)
        # 끊은 워커도 같은 세션으로 이어 쓸 수 있고, 다음 회차는 stopped로 남지 않는다.
        follow = self.worker("fix", "feat/12-login", "이어서")
        self.assertEqual(follow.stdout.splitlines()[-3], "status: finished")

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

    def test_unknown_name_is_reported(self):
        for command in ("status", "diff", "rm", "fix", "stop"):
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
        self.assertEqual(args[:4], ["-p", "테스트 실패를 고친다", "--resume", session])
        # 재개한 세션은 권한 옵션을 물려받지 않으므로 매번 다시 넘긴다.
        for command in (*self.READS, "git add calc.py", 'git commit -m "docs: --output 옵션 설명"', "python3 -m unittest -v"):
            with self.subTest(command=command):
                self.assertTrue(self.permits(command))
        for command in (*self.WRITES, "git push origin main", "./gradlew publish"):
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
        self.assertEqual([rule for rule in allowed if rule.startswith("Read(")], [f"Read(/{HARNESS}/review-standards.md)"])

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
        self.assertEqual([rule for rule in allowed if rule.startswith("Read(")], [])

    def test_fix_takes_an_instruction_from_stdin_or_a_file(self):
        docs = self.root / "resume"
        docs.mkdir()
        self.worker("run", "cto", "-", stdin="관점: CTO\n", cwd=docs)
        revised = "고친 자소서 전문:\n첫 문단 \"따옴표\"\n둘째 문단 $HOME `백틱`\n"
        follow = self.worker("fix", "cto", "-", stdin=revised, cwd=docs)
        self.assertEqual(follow.returncode, 0, follow.stderr)
        # 명령 치환이 끝 줄바꿈만 떼고, 따옴표·변수·백틱은 글자 그대로 넘긴다.
        self.assertEqual(self.last_call()["args"][1], revised.rstrip("\n"))
        # 있는 파일 경로를 주면 그 내용을 지시로 넘긴다. 상대 경로는 부른 폴더 기준이다.
        (docs / "round2.md").write_text("둘째 회차 지시\n표 `A`\n", encoding="utf-8")
        from_file = self.worker("fix", "cto", "round2.md", cwd=docs)
        self.assertEqual(from_file.returncode, 0, from_file.stderr)
        self.assertEqual(self.last_call()["args"][1], "둘째 회차 지시\n표 `A`")
        self.assertIn("지시를 파일에서 읽음: round2.md", from_file.stderr)
        # 파일이 아닌 문자열은 예전처럼 그대로 넘긴다.
        literal = self.worker("fix", "cto", "missing.md", cwd=docs)
        self.assertEqual(self.last_call()["args"][1], "missing.md")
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
        self.assertEqual(follow_args[:4], ["-p", "보강해서 다시 봐줘", "--resume", session])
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
        watch = subprocess.Popen(
            [WORKER, "watch", "feat/12-login"], cwd=self.repo, env=self.environment,
            stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
        )
        self.addCleanup(lambda: watch.poll() is None and watch.kill())
        time.sleep(1)
        self.assertIsNone(watch.poll(), "실행 중인 워커를 끝까지 따라 읽지 않고 먼저 끝남")
        release.touch()
        output = watch.communicate(timeout=15)[0]
        process.communicate(timeout=15)
        self.assertIn("→ Read", output)
        self.assertIn("== 완료 success", output)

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
