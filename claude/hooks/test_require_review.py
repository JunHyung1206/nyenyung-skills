import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

HOOK = Path(__file__).with_name("require_review.py")


def human(text="고쳐 줘"):
    return {"type": "user", "origin": {"kind": "human"}, "message": {"role": "user", "content": text}}


def tool_result(call=None, error=False, launched=False):
    block = {"type": "tool_result", "tool_use_id": call, "content": "ok", "is_error": error}
    record = {"type": "user", "message": {"role": "user", "content": [block]}}
    if launched:
        record["toolUseResult"] = {"isAsync": True, "status": "async_launched", "agentId": "a1"}
    return record


def review(reviewer="work-reviewer", call="review-1"):
    """리뷰어를 불러 결과까지 받은 기록."""
    return use("Agent", call=call, subagent_type=reviewer), tool_result(call)


def finished(call, status="completed"):
    return "<task-notification>\n<task-id>a1</task-id>\n<tool-use-id>{}</tool-use-id>\n<status>{}</status>".format(call, status)


def notification(text="<task-notification>done</task-notification>"):
    return {"type": "user", "isMeta": True, "origin": {"kind": "peer"}, "message": {"role": "user", "content": text}}


def use(name, sidechain=False, call=None, **inputs):
    return {"type": "assistant", "isSidechain": sidechain,
            "message": {"role": "assistant", "content": [{"type": "tool_use", "id": call, "name": name, "input": inputs}]}}


class RequireReviewHookTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name).resolve()
        self.project = self.root / "project"
        self.project.mkdir()
        self.transcript = self.root / "session.jsonl"

    def tearDown(self):
        self.tmp.cleanup()

    def code(self, name="app/service.py"):
        return str(self.project / name)

    def run_hook(self, *records, event=None, env=None):
        self.transcript.write_text("".join(json.dumps(r) + "\n" for r in records), encoding="utf-8")
        if event is None:
            event = {"transcript_path": str(self.transcript), "cwd": str(self.project), "stop_hook_active": False}
        payload = event if isinstance(event, str) else json.dumps(event)
        hook_env = {**os.environ, **(env or {})}
        if env is None or "AGENT_HARNESS_WORKER" not in env:
            hook_env.pop("AGENT_HARNESS_WORKER", None)
        result = subprocess.run([sys.executable, str(HOOK)], input=payload, text=True, capture_output=True, env=hook_env)
        self.assertEqual(result.returncode, 0, result.stderr)
        return result.stdout

    def assert_blocks(self, *records):
        self.assertEqual(json.loads(self.run_hook(*records))["decision"], "block")

    def assert_passes(self, *records):
        self.assertEqual(self.run_hook(*records), "")

    def test_code_edit_without_reviewer_blocks(self):
        self.assert_blocks(human(), use("Edit", file_path=self.code()), tool_result())

    def test_reviewer_after_edit_passes_even_if_fixes_follow(self):
        for reviewer in ("work-reviewer", "code-reviewer"):
            with self.subTest(reviewer=reviewer):
                self.assert_passes(human(), use("Write", file_path=self.code()), tool_result(),
                                   *review(reviewer),
                                   use("Edit", file_path=self.code()), tool_result())

    def test_review_that_failed_or_never_returned_blocks(self):
        edit, call = use("Edit", file_path=self.code()), use("Agent", call="review-1", subagent_type="work-reviewer")
        self.assert_blocks(human(), edit, call)
        self.assert_blocks(human(), edit, call, tool_result("review-1", error=True))
        # 다른 도구의 결과는 리뷰 결과가 아니다.
        self.assert_blocks(human(), edit, call, tool_result("other"), tool_result())

    def test_background_review_passes_while_running_and_blocks_once_it_fails(self):
        start = (human(), use("Edit", file_path=self.code()),
                 use("Agent", call="review-1", subagent_type="code-reviewer"), tool_result("review-1", launched=True))
        # 아직 도는 리뷰를 기다리며 멈추는 것은 막지 않는다.
        self.assert_passes(*start)
        self.assert_passes(*start, notification(finished("another-agent", "failed")))
        for status in ("failed", "killed", "stopped"):
            with self.subTest(status=status):
                self.assert_blocks(*start, notification(finished("review-1", status)))
        # 알림은 대기 중에 오면 user 레코드로, 작업 중에 오면 queue-operation·attachment 레코드로 남는다.
        for record in ({"type": "user", "origin": {"kind": "task-notification"}, "message": {"content": finished("review-1", "failed")}},
                       {"type": "queue-operation", "operation": "enqueue", "content": finished("review-1", "failed")},
                       {"type": "attachment", "attachment": {"type": "queued_command", "prompt": finished("review-1", "failed")}}):
            with self.subTest(record=record["type"]):
                self.assert_blocks(*start, record)
        # 도구 출력이나 요청 사본에 인용된 알림 글자는 리뷰 상태를 바꾸지 않는다.
        for text in (finished("review-1"), finished("another-agent", "failed") + finished("review-1")):
            quoted = tool_result("bash-1") | {"message": {"role": "user", "content": [
                {"type": "tool_result", "tool_use_id": "bash-1", "content": text}]}}
            with self.subTest(quoted=text):
                self.assert_blocks(*start, notification(finished("review-1", "failed")), quoted,
                                   {"type": "api-request-blob", "content": [{"type": "text", "text": text}]})
        self.assert_passes(human(), use("Edit", file_path=self.code()), *review(),
                           tool_result("bash-1") | {"message": {"role": "user", "content": [
                               {"type": "tool_result", "tool_use_id": "bash-1", "content": finished("review-1", "failed")}]}})
        # 잘린 알림의 id를 다음 알림의 상태와 짝짓지 않는다.
        cut = "<task-notification>\n<tool-use-id>review-1</tool-use-id>\n" + finished("another-agent")
        self.assert_blocks(*start, notification(finished("review-1", "failed")), notification(cut))
        # 실패한 리뷰를 다시 불러 끝까지 받으면 통과하고, 다시 부른 것도 실패하면 막는다.
        again = (*start, notification(finished("review-1", "failed")),
                 use("Agent", call="review-2", subagent_type="code-reviewer"), tool_result("review-2", launched=True))
        self.assert_passes(*again, notification(finished("review-2")))
        self.assert_blocks(*again, notification(finished("review-2", "killed")))

    def test_other_agent_does_not_count_as_review(self):
        self.assert_blocks(human(), use("Edit", file_path=self.code()), use("Agent", subagent_type="Explore"),
                           use("Agent"))

    def test_delegating_to_implementer_counts_as_code_edit(self):
        delegated = (human(), use("Agent", call="impl-1", subagent_type="implementer"), tool_result("impl-1"))
        self.assert_blocks(*delegated)
        self.assert_blocks(human(), *review(), *delegated[1:])
        self.assert_passes(*delegated, *review())
        self.assert_passes(human(), use("Agent", call="gp-1", subagent_type="general-purpose"), tool_result("gp-1"))

    def test_review_from_earlier_turn_does_not_cover_new_edit(self):
        self.assert_blocks(human(), use("Edit", file_path=self.code()), *review(),
                           human("하나 더 바꿔 줘"), use("Edit", file_path=self.code()))

    def test_review_before_edit_in_same_turn_does_not_count(self):
        self.assert_blocks(human(), *review(), use("Edit", file_path=self.code()))

    def test_edit_from_earlier_turn_alone_passes(self):
        text_blocks = {"type": "user", "origin": {"kind": "human"},
                       "message": {"role": "user", "content": [{"type": "text", "text": "설명만 해 줘"}]}}
        no_origin = {"type": "user", "message": {"role": "user", "content": "설명만 해 줘"}}
        for prompt in (human("설명만 해 줘"), text_blocks, no_origin):
            with self.subTest(prompt=prompt):
                self.assert_passes(human(), use("Edit", file_path=self.code()), prompt)

    def test_notification_is_not_a_turn_boundary(self):
        self.assert_blocks(human(), use("Edit", file_path=self.code()), notification(),
                           notification("Another Claude session sent a message: report"))
        self.assert_passes(human(), use("Edit", file_path=self.code()), *review(),
                           notification(), use("Edit", file_path=self.code()))

    def test_docs_config_and_outside_files_pass(self):
        for path in (str(self.project / "README.md"), str(self.project / "settings.json"),
                     str(self.root / "scratchpad" / "probe.py"), str(self.project) + "-other/x.py"):
            with self.subTest(path=path):
                self.assert_passes(human(), use("Write", file_path=path))

    def test_notebook_and_sidechain_edits(self):
        self.assert_blocks(human(), use("NotebookEdit", notebook_path=self.code("analysis.ipynb")))
        self.assert_blocks(human(), use("MultiEdit", file_path=self.code()))
        self.assert_passes(human(), use("Edit", sidechain=True, file_path=self.code()))

    def test_stop_hook_active_does_not_block_again(self):
        records = (human(), use("Edit", file_path=self.code()))
        event = {"transcript_path": str(self.transcript), "cwd": str(self.project), "stop_hook_active": True}
        self.assertEqual(self.run_hook(*records, event=event), "")

    def test_worker_session_skips_review_block(self):
        records = (human(), use("Edit", file_path=self.code()))
        self.assertEqual(self.run_hook(*records, env={"AGENT_HARNESS_WORKER": "1"}), "")
        self.assertEqual(json.loads(self.run_hook(*records, env={"AGENT_HARNESS_WORKER": "0"}))["decision"], "block")

    def test_unreadable_input_does_not_block(self):
        missing = {"transcript_path": str(self.root / "missing.jsonl"), "cwd": str(self.project)}
        for event in ("{", "null", "[]", "{}", missing, {"transcript_path": str(self.transcript)},
                      {"transcript_path": "bad\u0000path", "cwd": str(self.project)}):
            with self.subTest(event=event):
                self.assertEqual(self.run_hook(human(), use("Edit", file_path=self.code()), event=event), "")
        self.transcript.write_text("{broken\n[]\n\"text\"\n", encoding="utf-8")
        result = subprocess.run([sys.executable, str(HOOK)], text=True, capture_output=True,
                                input=json.dumps({"transcript_path": str(self.transcript), "cwd": str(self.project)}))
        self.assertEqual((result.returncode, result.stdout), (0, ""))


if __name__ == "__main__":
    unittest.main()
