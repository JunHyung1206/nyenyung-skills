import io
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
import judge_review  # noqa: E402

REPORT = """## 리뷰 결과
요약입니다.

### 지적 1: 취소한 예약이 다시 잡힌다
`ReservationService.java:40` 취소 뒤 재시도가 상태를 덮어쓴다.

### 지적 2: 이름이 모호하다
`run()`을 `refinePage()`로 바꾸면 읽기 쉽다.
#### 근거
호출처 3곳.

### 지적 3: 관리자 화면도 고치자
이번 작업과 상관없는 관리자 목록 정렬.

## 결함 주입 제안
- `ReservationService.java:40` 줄 삭제 → 실패해야 할 테스트: 취소_뒤_재시도
"""


def jev(scores, sent=None):
    """지적 글에 든 낱말로 확률을 정하는 가짜 호출. 실제 요청 본문을 읽어 답한다."""
    def post(body, key):
        request = json.loads(body)
        if sent is not None:
            sent.append(request)
        answers = {}
        for name, question in request["questions"].items():
            kind = name.rstrip("0123456789")
            answers[name] = {"type": "noul", "noul": next(
                (p[kind] for word, p in scores.items() if word in question["instructions"]), 0.5)}
        return {"answers": answers}
    return post


def must_not_call(body, key):
    raise AssertionError("Jev를 부르면 안 된다")


SCORES = {"취소한 예약": {"scope": 0.92, "correctness": 0.9},
          "이름이 모호": {"scope": 0.81, "correctness": 0.1},
          "관리자 화면": {"scope": 0.2, "correctness": 0.3}}


class HookTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = Path(tmp.name)
        pending = mock.patch.object(judge_review, "PENDING_DIR", self.dir / "pending")
        pending.start()
        self.addCleanup(pending.stop)
        self.main_transcript = self.dir / "main.jsonl"
        self.main_transcript.write_text("\n".join(json.dumps(r, ensure_ascii=False) for r in [
            {"type": "user", "uuid": "u1", "message": {"role": "user", "content": "예약 취소 뒤 재시도 버그 고쳐줘"}},
            {"type": "assistant", "uuid": "a1", "message": {"role": "assistant", "content": [{"type": "text", "text": "고쳤습니다."}]}},
            {"type": "user", "uuid": "t1", "message": {"role": "user", "content": [{"type": "tool_result", "tool_use_id": "x", "content": "도구 출력"}]}},
            {"type": "user", "uuid": "s1", "isMeta": True, "message": {"role": "user", "content": "<system-reminder>알림</system-reminder>"}},
            {"type": "user", "uuid": "u2", "message": {"role": "user", "content": "리뷰 받아봐"}},
        ]) + "\n", encoding="utf-8")
        self.agent_transcript = self.dir / "agent.jsonl"
        self.agent_transcript.write_text(json.dumps(
            {"type": "user", "isSidechain": True, "message": {"role": "user", "content": "취소 재시도 수정 diff를 리뷰해 주세요"}},
            ensure_ascii=False) + "\n", encoding="utf-8")

    def event(self, **change):
        event = {"hook_event_name": "SubagentStop", "agent_type": "code-reviewer", "agent_id": "a1b2",
                 "last_assistant_message": REPORT, "transcript_path": str(self.main_transcript),
                 "agent_transcript_path": str(self.agent_transcript)}
        event.update(change)
        return event

    def run_main(self, event, post, key="key"):
        out = io.StringIO()
        with mock.patch.object(judge_review, "_post", post), mock.patch.dict("os.environ", {"TYPESAFE_API_KEY": key} if key else {}, clear=True), \
                mock.patch("sys.stdin", io.StringIO(json.dumps(event, ensure_ascii=False))), mock.patch("sys.stdout", out):
            judge_review.main()
        return json.loads(out.getvalue()) if out.getvalue().strip() else None

    def judged(self, event, post, key="key"):
        """리뷰어가 끝날 때 판정하고, 그 리뷰어의 완료 알림이 오면 메인에 넣는 글을 돌려준다."""
        self.assertIsNone(self.run_main(event, post, key))  # 리뷰어를 막지 않는다
        output = self.run_main(self.notification(event.get("agent_id")), must_not_call)
        return output["hookSpecificOutput"]["additionalContext"] if output else None

    @staticmethod
    def notification(agent_id):
        return {"hook_event_name": "UserPromptSubmit",
                "prompt": "<task-notification>\n<task-id>{}</task-id>\n<tool-use-id>toolu_1</tool-use-id>\n"
                          "<status>completed</status>\n</task-notification>".format(agent_id)}

    def test_main_gets_a_verdict_per_finding_and_rereview_for_fixed_correctness(self):
        for reviewer in ["code-reviewer", "work-reviewer"]:
            with self.subTest(reviewer=reviewer):
                self.check_verdict(reviewer)

    def check_verdict(self, reviewer):
        sent = []
        reason = self.judged(self.event(agent_type=reviewer), jev(SCORES, sent))
        self.assertTrue(reason.startswith("방금 돌아온 {} 리뷰 결과의 Jev 판정이다.".format(reviewer)))
        block = reason[reason.index("## Jev 판정"):].splitlines()
        self.assertEqual(block[2:], [
            "- 지적 1: 범위 안(0.92) · 정확성 결함 맞음(0.90) → 사실이면 고친다",
            "- 지적 2: 범위 안(0.81) · 정확성 결함 아님(0.10) → 사실이면 고친다",
            "- 지적 3: 범위 밖(0.20) → 고치지 않고 남은 지적으로 보고한다",
            "재리뷰: 지적 1을 고치면 같은 리뷰를 다시 받는다(같은 리뷰는 2회까지).",
        ])
        self.assertEqual(len(sent[0]["questions"]), 6)
        state = sent[0]["state"]
        self.assertEqual(state["user_request"], "예약 취소 뒤 재시도 버그 고쳐줘\n---\n리뷰 받아봐")
        self.assertEqual(state["review_brief"], "취소 재시도 수정 diff를 리뷰해 주세요")

    def test_each_finding_runs_to_the_next_heading_so_fault_proposals_are_not_judged(self):
        sent = []
        self.run_main(self.event(), jev(SCORES, sent))
        asked = [q["instructions"] for name, q in sent[0]["questions"].items() if name.startswith("scope")]
        self.assertEqual(len(asked), 3)
        self.assertIn("호출처 3곳", asked[1])  # #### 하위 제목은 지적 안에 남는다
        self.assertFalse(any("결함 주입" in text or "실패해야 할 테스트" in text for text in asked))

    def test_comment_line_in_a_code_block_stays_inside_the_finding(self):
        report = "### 지적 1: 취소한 예약이 다시 잡힌다\n```python\n# 재시도가 상태를 덮는다\nretry(order)\n```\n끝 문장\n\n## 미검증\n없음"
        sent = []
        self.run_main(self.event(last_assistant_message=report), jev(SCORES, sent))
        asked = sent[0]["questions"]["scope0"]["instructions"]
        self.assertIn("# 재시도가 상태를 덮는다", asked)
        self.assertIn("끝 문장", asked)
        self.assertNotIn("미검증", asked)

    def test_repeated_finding_numbers_are_a_failure_because_the_verdict_could_not_say_which(self):
        report = "### 지적 1: 취소한 예약\n본문\n\n## 테스트 지적\n### 지적 1: 이름이 모호\n본문"
        def must_not_call(body, key):
            raise AssertionError("Jev를 부르면 안 된다")
        reason = self.judged(self.event(last_assistant_message=report), must_not_call)
        self.assertIn("Jev로 판정하지 못했다(ValueError: 지적 번호가 겹친다: 1, 1)", reason)

    def test_unclosed_code_block_is_a_failure_instead_of_silently_dropping_later_findings(self):
        report = "### 지적 1: 취소한 예약\n```python\nretry(order)\n\n### 지적 2: 이름이 모호\n본문"
        def must_not_call(body, key):
            raise AssertionError("Jev를 부르면 안 된다")
        reason = self.judged(self.event(last_assistant_message=report), must_not_call)
        self.assertIn("Jev로 판정하지 못했다(ValueError: 코드 블록이 닫히지 않아", reason)

    def test_no_rereview_when_no_in_scope_finding_is_a_correctness_defect(self):
        scores = dict(SCORES, **{"취소한 예약": {"scope": 0.3, "correctness": 0.95}})
        reason = self.judged(self.event(), jev(scores))
        self.assertIn("- 지적 1: 범위 밖(0.30)", reason)
        self.assertTrue(reason.endswith("재리뷰: 받지 않는다."))

    def test_thresholds_are_inclusive_at_the_boundary(self):
        report = "### 지적 1: 취소한 예약이 다시 잡힌다\n본문\n\n### 지적 2: 이름이 모호하다\n본문"
        at = {"취소한 예약": {"scope": 0.5, "correctness": 0.8}, "이름이 모호": {"scope": 0.49, "correctness": 0.9}}
        reason = self.judged(self.event(last_assistant_message=report), jev(at))
        self.assertIn("- 지적 1: 범위 안(0.50) · 정확성 결함 맞음(0.80)", reason)
        self.assertIn("- 지적 2: 범위 밖(0.49)", reason)
        self.assertIn("재리뷰: 지적 1을 고치면", reason)
        below = {"취소한 예약": {"scope": 0.9, "correctness": 0.79}}
        reason = self.judged(self.event(last_assistant_message=report), jev(below))
        self.assertIn("- 지적 1: 범위 안(0.90) · 정확성 결함 아님(0.79)", reason)
        self.assertTrue(reason.endswith("재리뷰: 받지 않는다."))

    def test_failed_call_is_reported_in_the_block_instead_of_judging(self):
        def broken(body, key):
            raise OSError("timed out")
        reason = self.judged(self.event(), broken)
        self.assertIn("Jev로 판정하지 못했다(OSError: timed out)", reason)
        self.assertIn("직접 판단한다", reason)
        self.assertNotIn("범위 안", reason)

    def test_answer_missing_a_finding_is_a_failure_not_a_partial_verdict(self):
        def partial(body, key):
            return {"answers": {"scope0": {"type": "noul", "noul": 0.9}, "correctness0": {"type": "noul", "noul": 0.9}}}
        reason = self.judged(self.event(), partial)
        self.assertIn("Jev로 판정하지 못했다(KeyError", reason)
        self.assertNotIn("- 지적 1", reason)

    def test_does_nothing_for_other_agents_continuations_reports_without_findings_or_without_key(self):
        def must_not_call(body, key):
            raise AssertionError("Jev를 부르면 안 된다")
        for event in [self.event(agent_type="Explore"), self.event(last_assistant_message="## 결과\n확인된 지적이 없습니다.")]:
            self.assertIsNone(self.judged(event, must_not_call))
        self.assertIsNone(self.judged(self.event(), must_not_call, key=None))

    def test_missing_transcripts_still_judge_with_empty_state(self):
        sent = []
        context = self.judged(self.event(transcript_path=str(self.dir / "none.jsonl"), agent_transcript_path=None), jev(SCORES, sent))
        self.assertIn("## Jev 판정", context)
        self.assertEqual(sent[0]["state"], {"user_request": "", "review_brief": ""})

    def test_long_conversation_keeps_the_first_request_that_scope_is_judged_against(self):
        long_transcript = self.dir / "long.jsonl"
        records = [{"type": "user", "uuid": "u0", "message": {"role": "user", "content": "첫 목표: 예약 취소 뒤 재시도 버그만 고쳐줘"}}]
        records += [{"type": "user", "uuid": f"u{i}", "message": {"role": "user", "content": f"중간 메시지 {i} " + "가" * 900}}
                    for i in range(1, 11)]
        long_transcript.write_text("\n".join(json.dumps(r, ensure_ascii=False) for r in records), encoding="utf-8")
        sent = []
        self.run_main(self.event(transcript_path=str(long_transcript)), jev(SCORES, sent))
        request = sent[0]["state"]["user_request"]
        self.assertIn("…", request)  # 넘쳐서 잘렸다
        self.assertTrue(request.startswith("첫 목표: 예약 취소 뒤 재시도 버그만 고쳐줘"))

    def test_verdict_reaches_main_once_and_only_with_that_reviewers_notification(self):
        self.assertIsNone(self.run_main(self.event(), jev(SCORES)))
        self.assertIsNone(self.run_main(self.notification("other"), must_not_call))
        self.assertIsNone(self.run_main({"hook_event_name": "UserPromptSubmit", "prompt": "a1b2 리뷰 어떻게 됐어?"}, must_not_call))
        output = self.run_main(self.notification("a1b2"), must_not_call)["hookSpecificOutput"]
        self.assertEqual(output["hookEventName"], "UserPromptSubmit")
        self.assertIn("- 지적 1: 범위 안(0.92)", output["additionalContext"])
        self.assertIsNone(self.run_main(self.notification("a1b2"), must_not_call))

    def test_synchronous_result_gets_the_verdict_but_a_background_launch_does_not(self):
        self.run_main(self.event(), jev(SCORES))
        launched = {"hook_event_name": "PostToolUse", "tool_name": "Agent",
                    "tool_response": {"status": "async_launched", "agentId": "a1b2"}}
        self.assertIsNone(self.run_main(launched, must_not_call))
        done = dict(launched, tool_response={"status": "completed", "agentId": "a1b2", "content": []})
        output = self.run_main(done, must_not_call)["hookSpecificOutput"]
        self.assertEqual(output["hookEventName"], "PostToolUse")
        self.assertIn("- 지적 3: 범위 밖(0.20)", output["additionalContext"])

    def test_two_reviewers_finishing_together_both_reach_main(self):
        self.run_main(self.event(), jev(SCORES))
        self.run_main(self.event(agent_id="c3d4", agent_type="work-reviewer"), jev(SCORES))
        prompt = self.notification("a1b2")["prompt"] + "\n" + self.notification("c3d4")["prompt"]
        context = self.run_main({"hook_event_name": "UserPromptSubmit", "prompt": prompt}, must_not_call)
        text = context["hookSpecificOutput"]["additionalContext"]
        self.assertIn("방금 돌아온 code-reviewer 리뷰 결과", text)
        self.assertIn("방금 돌아온 work-reviewer 리뷰 결과", text)

    def test_no_judgment_without_an_agent_id_to_deliver_it_under(self):
        for agent_id in [None, "../"]:
            self.assertIsNone(self.run_main(self.event(agent_id=agent_id), must_not_call))
        self.assertFalse((self.dir / "pending").exists())


if __name__ == "__main__":
    unittest.main()
