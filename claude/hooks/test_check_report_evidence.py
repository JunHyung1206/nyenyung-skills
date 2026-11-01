import io
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, str(Path(__file__).parent))
import check_report_evidence as hook  # noqa: E402


def human(text):
    return {"type": "user", "message": {"role": "user", "content": text}}


def assistant(*parts):
    return {"type": "assistant", "message": {"role": "assistant", "content": list(parts)}}


def tool_use(call_id, name, **tool_input):
    return {"type": "tool_use", "id": call_id, "name": name, "input": tool_input}


def tool_result(call_id, text, is_error=False):
    return {"type": "user", "message": {"role": "user", "content": [
        {"type": "tool_result", "tool_use_id": call_id, "content": text, "is_error": is_error}]}}


def notification(kind, content, **origin):
    return {"type": "user", "origin": {"kind": kind, **origin}, "message": {"role": "user", "content": content}}


def text(value):
    return {"type": "text", "text": value}


def answer(value):
    return {"answers": {"unbacked_pass": {"noul": value}}}


class TurnEvidenceTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.transcript = Path(self.tmp.name) / "session.jsonl"

    def tearDown(self):
        self.tmp.cleanup()

    def write(self, *records):
        self.transcript.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in records),
                                   encoding="utf-8")

    def test_reads_only_this_turn_bash_and_agent_results_and_last_text(self):
        self.write(
            human("이전 요청"),
            assistant(tool_use("old", "Bash", command="echo old")),
            tool_result("old", "old"),
            human("<system-reminder>무시</system-reminder>이번 요청"),
            assistant(text("시작할게요."), tool_use("r", "Read", file_path="a.py"), tool_use("b", "Bash", command="pytest")),
            tool_result("r", "파일 내용"),
            tool_result("b", "collected 5 items" + "x" * 600 + "5 passed"),
            assistant(tool_use("a", "Agent", description="diff 리뷰", prompt="긴 프롬프트")),
            tool_result("a", [{"type": "text", "text": "Async agent launched"}]),
            {"type": "user", "isMeta": True, "message": {"role": "user", "content": "Stop hook feedback"}},
            notification("task-notification", "<task-notification>\n<task-id>bx1</task-id>\n"
                         "<output-file>/tmp/tasks/bx1.output</output-file>\n<status>completed</status>\n"
                         "<summary>Background command \"전체 테스트\" completed (exit code 0)</summary>\n"
                         "</task-notification>"),
            notification("task-notification", "<task-notification><event>M5 KILLED tests=1437 failed=4 94s</event>"
                         "</task-notification>"),
            notification("peer", "Another Claude session sent a message", name="code-reviewer",
                         handbackReportText="테스트 12개 통과, 문제 없음"),
            human("<system-reminder>알림만</system-reminder>"),
            assistant(tool_use("m", "Monitor", description="빌드 대기", command="tail -f build.log")),
            tool_result("m", "Monitor started (task b1, expires in 30m). You will be notified on each event."),
            assistant(text("테스트가 통과했어요.")),
        )
        calls, results, report = hook.turn_evidence(self.transcript)
        self.assertEqual(set(calls), {"r", "b", "a", "m"})
        self.assertEqual([(r["tool"], r["input"]) for r in results], [
            ("Bash", "pytest"), ("Agent", "diff 리뷰"), ("task-notification", ""), ("task-notification", ""),
            ("Agent", "code-reviewer")])
        self.assertEqual([r["output"] for r in results[1:]], [
            "Async agent launched", 'Background command "전체 테스트" completed (exit code 0)',
            "M5 KILLED tests=1437 failed=4 94s", "테스트 12개 통과, 문제 없음"])
        self.assertTrue(results[0]["output"].startswith("collected 5 items"))
        self.assertTrue(results[0]["output"].endswith("5 passed"))
        self.assertLessEqual(len(results[0]["output"]), hook.OUTPUT_CHARS + 3)
        self.assertEqual(report, "테스트가 통과했어요.")

    def test_long_report_keeps_conclusion_and_ending(self):
        report = "결론: 테스트 통과" + "가" * 5000 + "끝: 미검증 없음"
        sent = hook.request_body([], report)["state"]["final_report"]
        self.assertTrue(sent.startswith("결론: 테스트 통과") and sent.endswith("끝: 미검증 없음"))
        self.assertLessEqual(len(sent), hook.REPORT_CHARS + 3)

    def test_human_message_with_origin_starts_the_turn(self):
        self.write(assistant(tool_use("old", "Bash", command="echo old")), tool_result("old", "old"),
                   notification("human", "새 요청"), assistant(text("답이에요.")))
        self.assertEqual(hook.turn_evidence(self.transcript), ({}, [], "답이에요."))

    def test_turn_without_tools_has_no_calls(self):
        self.write(human("질문"), assistant(text("답이에요.")))
        calls, results, report = hook.turn_evidence(self.transcript)
        self.assertEqual((calls, results, report), ({}, [], "답이에요."))


class DecisionTests(unittest.TestCase):
    def test_blocks_only_when_unbacked_claim_is_likely(self):
        self.assertTrue(hook.should_block(answer(0.9)))
        self.assertTrue(hook.should_block(answer(0.7)))
        self.assertFalse(hook.should_block(answer(0.69)))
        self.assertFalse(hook.should_block(answer(0.5)))
        self.assertFalse(hook.should_block(answer(0.1)))

    def test_invalid_answer_is_an_error_not_a_verdict(self):
        for value in (1.5, float("nan"), True, "0.9"):
            with self.assertRaises(ValueError):
                hook.should_block(answer(value))


class HookMainTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.transcript = Path(self.tmp.name) / "session.jsonl"
        records = [human("요청"), assistant(tool_use("b", "Bash", command="git diff")), tool_result("b", "diff"),
                   assistant(text("테스트가 모두 통과했어요."))]
        self.transcript.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in records), encoding="utf-8")
        self.asked = []

    def tearDown(self):
        self.tmp.cleanup()

    def run_main(self, event, reply=None, key="k"):
        def fake_ask(body, _key):
            self.asked.append(body)
            if isinstance(reply, Exception):
                raise reply
            return reply

        with mock.patch.object(hook, "ask", fake_ask), \
                mock.patch.dict(os.environ, {"TYPESAFE_API_KEY": key} if key else {}, clear=not key), \
                mock.patch("sys.stdin", io.StringIO(json.dumps(event))), \
                mock.patch("sys.stdout", new_callable=io.StringIO) as out, \
                mock.patch("sys.stderr", new_callable=io.StringIO):
            hook.main()
        return out.getvalue()

    def event(self, **extra):
        return {"transcript_path": str(self.transcript), **extra}

    def test_blocks_with_reason_and_sends_last_assistant_message(self):
        out = self.run_main(self.event(last_assistant_message="빌드가 성공했어요."), reply=answer(0.95))
        self.assertEqual(json.loads(out), {"decision": "block", "reason": hook.REASON})
        state = self.asked[0]["state"]
        self.assertEqual(state["final_report"], "빌드가 성공했어요.")
        self.assertEqual(state["results"][0]["input"], "git diff")

    def test_final_report_after_a_subagent_report_is_still_checked(self):
        with open(self.transcript, "a", encoding="utf-8") as f:
            f.write(json.dumps(notification("peer", "report", name="reviewer", handbackReportText="문제 없음")) + "\n")
            f.write(json.dumps(assistant(text("리뷰도 통과했어요."))) + "\n")
        self.run_main(self.event(), reply=answer(0.1))
        self.assertEqual([r["tool"] for r in self.asked[0]["state"]["results"]], ["Bash", "Agent"])

    def test_backed_report_passes(self):
        self.assertEqual(self.run_main(self.event(), reply=answer(0.1)), "")

    def test_second_stop_after_a_block_does_not_ask(self):
        self.assertEqual(self.run_main(self.event(stop_hook_active=True), reply=answer(0.95)), "")
        self.assertEqual(self.asked, [])

    def test_turn_without_tools_does_not_ask(self):
        self.transcript.write_text(json.dumps(human("질문")) + "\n" + json.dumps(assistant(text("통과했어요."))) + "\n",
                                   encoding="utf-8")
        self.assertEqual(self.run_main(self.event(), reply=answer(0.95)), "")
        self.assertEqual(self.asked, [])

    def test_missing_key_does_not_ask(self):
        self.assertEqual(self.run_main(self.event(), reply=answer(0.95), key=None), "")
        self.assertEqual(self.asked, [])

    def test_failed_jev_call_does_not_block(self):
        self.assertEqual(self.run_main(self.event(), reply=OSError("timeout")), "")

    def test_malformed_answer_does_not_block(self):
        self.assertEqual(self.run_main(self.event(), reply={"answers": {}}), "")


if __name__ == "__main__":
    unittest.main()
