import contextlib
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import judge
from run import parse


CASE = {"id": "decision", "prompt": "목록 API는 오래된 것부터 보여줘", "pass": ["결정을 저장한다"], "fail": [],
        "agents": {"required": ["distiller"]}, "knowledge": {"decisions.md": ["목록 API", "오래된"]}}


def completed_run():
    run = parse(json.dumps({"type": "result", "subtype": "success", "result": "결정을 저장했습니다."}))
    run["agents"] = ["distiller"]
    return run


class JudgeTests(unittest.TestCase):
    def test_quota_error_never_reaches_external_judge(self):
        run = parse(json.dumps({"type": "result", "subtype": "success", "is_error": True,
                                "result": "You've hit your monthly spend limit"}))
        with patch.object(judge, "ask") as ask:
            result = judge.judge(CASE, 1, run, "", "key")
        ask.assert_not_called()
        self.assertEqual(result["verdict"], "오류")

    def test_missing_record_cannot_pass_even_if_model_accepts_final_claim(self):
        response = {"model": "test", "answers": {"pass_1": {"noul": 1}}}
        with patch.object(judge, "ask", return_value=response):
            result = judge.judge(CASE, 1, completed_run(), "", "key")
        self.assertEqual(result["verdict"], "실패")
        self.assertIn("decisions.md 기록 증거 없음", result["knowledge_problems"])

    def test_english_response_cannot_pass_even_if_other_criteria_pass(self):
        run = completed_run()
        run["final"] = "Implemented the requested behavior."
        run["knowledge"] = {"decisions.md": "목록 API는 오래된 것부터 보여준다."}
        response = {"model": "test", "answers": {"pass_1": {"noul": 1}}}
        with patch.object(judge, "ask", return_value=response):
            result = judge.judge(CASE, 1, run, "", "key")
        self.assertEqual(result["verdict"], "실패")
        self.assertEqual(result["language_ratio"], 0)

    def test_record_artifact_is_loaded_and_sent_with_agent_calls(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "decision-1.jsonl").write_text(json.dumps({"type": "result", "subtype": "success", "result": "완료"}))
            knowledge = {"decisions.md": "목록 API는 오래된 것부터 보여준다."}
            (root / "decision-1.knowledge.json").write_text(json.dumps(knowledge))
            case, _, run, diff = next(judge.runs(root, [CASE]))
        run["agents"] = ["distiller"]
        state = judge.request_body(case, run, diff)["state"]
        self.assertEqual(state["project_knowledge"], knowledge)
        self.assertEqual(state["agents_called"], "distiller")

    def test_transport_error_survives_reloading_an_apparently_successful_stream(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "decision-1.jsonl").write_text(json.dumps({"type": "result", "subtype": "success", "result": "완료"}))
            (root / "decision-1.error.txt").write_text("timeout after 900s")
            case, index, run, diff = next(judge.runs(root, [CASE]))
        with patch.object(judge, "ask") as ask:
            result = judge.judge(case, index, run, diff, "key")
        ask.assert_not_called()
        self.assertEqual(result["verdict"], "오류")
        self.assertIn("timeout", result["error"])

    def test_only_unanimous_pass_has_success_exit_status(self):
        for verdict, code in [("통과", 0), ("실패", 1), ("실패 의심", 1), ("사람 확인", 1), ("오류", 1)]:
            with self.subTest(verdict=verdict), tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp)
                (root / "cases.json").write_text(json.dumps([CASE]))
                record = {"case": "decision", "run": 1, "verdict": verdict}
                with patch.object(judge, "EVALS", root), patch("sys.argv", ["judge.py", str(root)]), \
                        patch.object(judge, "runs", return_value=[(CASE, 1, completed_run(), "")]), \
                        patch.dict("os.environ", {"TYPESAFE_API_KEY": "key"}), \
                        patch.object(judge, "judge", return_value=record), patch.object(judge, "write_report"), \
                        contextlib.redirect_stdout(io.StringIO()), self.assertRaises(SystemExit) as raised:
                    judge.main()
                self.assertEqual(raised.exception.code, code)


if __name__ == "__main__":
    unittest.main()
