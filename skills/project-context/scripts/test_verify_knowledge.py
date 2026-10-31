import contextlib
import io
import http.client
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import urllib.error

import verify_knowledge as verify


def response(preserved, changed):
    return {"answers": {"preserved": {"noul": preserved}, "changed": {"noul": changed}}}


class VerifyKnowledgeTests(unittest.TestCase):
    def test_contradiction_and_ambiguity_do_not_pass(self):
        for scores, expected in [((.9, .1), "의미 보존"), ((.1, .9), "의미 변경"),
                                 ((.5, .5), "불확실"), ((.9, .9), "불확실"), ((.1, .1), "불확실")]:
            with self.subTest(scores=scores):
                self.assertEqual(verify.classify(response(*scores)), expected)

    def test_invalid_or_missing_probabilities_are_errors(self):
        for value in (float('nan'), float('inf'), -1, 2, True, "0.9"):
            with self.subTest(value=value), self.assertRaises(ValueError):
                verify.classify(response(value, .1))
        with self.assertRaises(KeyError):
            verify.classify({"answers": {}})

    def test_request_reads_only_selected_saved_entry(self):
        with tempfile.TemporaryDirectory() as tmp:
            memory = Path(tmp)
            (memory / "knowledge").mkdir()
            saved = "- 중복은 필요한 경우에만 제거한다."
            (memory / "knowledge/decisions.md").write_text("# Decisions\n\n" + saved + "\n- 무관한 비공개 기록\n")
            with patch.object(verify, "resolve_project", return_value={"memory_dir": tmp}):
                body = verify.request_body(tmp, {"user_quote": "중복은 필요할 때만 제거하자", "record": "decisions.md", "line": 3})
            self.assertEqual(body["state"]["saved_entry"], saved)
            self.assertNotIn("비공개", json.dumps(body, ensure_ascii=False))

    def test_agreed_proposal_is_sent_as_context_only_when_given(self):
        with tempfile.TemporaryDirectory() as tmp:
            memory = Path(tmp)
            (memory / "knowledge").mkdir()
            (memory / "knowledge/decisions.md").write_text("- 중복은 필요한 경우에만 제거한다.\n")
            item = {"user_quote": "응 그렇게 하자", "record": "decisions.md", "line": 1}
            with patch.object(verify, "resolve_project", return_value={"memory_dir": tmp}):
                plain = verify.request_body(tmp, item)
                agreed = verify.request_body(tmp, {**item, "context": "중복은 필요할 때만 제거할까요?"})
                for bad in ("", "  ", 3):
                    with self.subTest(context=bad), self.assertRaises(ValueError):
                        verify.request_body(tmp, {**item, "context": bad})
            self.assertNotIn("agreed_context", plain["state"])
            self.assertEqual(plain["questions"], verify.QUESTIONS)
            self.assertEqual(agreed["state"].get("agreed_context"), "중복은 필요할 때만 제거할까요?")
            for name, question in agreed["questions"].items():
                self.assertIn("`agreed_context`", question["instructions"])
                self.assertEqual(question["criteria"], verify.QUESTIONS[name]["criteria"])

    def test_external_symlink_and_non_entry_line_are_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            memory = root / "memory"
            (memory / "knowledge").mkdir(parents=True)
            outside = root / "outside.md"
            outside.write_text("- outside")
            path = memory / "knowledge/decisions.md"
            path.symlink_to(outside)
            item = {"user_quote": "원문", "record": "decisions.md", "line": 1}
            with patch.object(verify, "resolve_project", return_value={"memory_dir": str(memory)}):
                with self.assertRaises(ValueError):
                    verify.request_body(tmp, item)
                path.unlink()
                path.write_text("# Decisions\n")
                with self.assertRaises(ValueError):
                    verify.request_body(tmp, item)

    def test_cli_status_and_api_errors_leave_records_unchanged(self):
        for api_result, code in [(response(.9,.1), 0), (response(.1,.9), 1), (response(.5,.5), 1),
                                 (urllib.error.URLError("unavailable"), 2), (http.client.IncompleteRead(b"partial"), 2)]:
            with self.subTest(code=code), tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp)
                (root / "knowledge").mkdir()
                record = root / "knowledge/decisions.md"
                record.write_text("- 모든 중복을 제거한다\n")
                original = record.read_bytes()
                item = {"user_quote": "중복은 필요할 때만 제거하자", "record": "decisions.md", "line": 1}
                output = io.StringIO()
                with patch("sys.argv", ["verify", "--cwd", tmp]), patch("sys.stdin", io.StringIO(json.dumps(item))), \
                        patch.dict(os.environ, {"TYPESAFE_API_KEY": "test-key"}), \
                        patch.object(verify, "resolve_project", return_value={"memory_dir": tmp}), \
                        patch.object(verify, "ask", **({"side_effect": api_result} if isinstance(api_result, Exception) else {"return_value": api_result})), \
                        contextlib.redirect_stdout(output):
                    self.assertEqual(verify.main(), code)
                self.assertNotIn("test-key", output.getvalue())
                self.assertEqual(record.read_bytes(), original)

    def test_dry_run_does_not_need_key_or_call_api(self):
        item = {"user_quote": "원문", "record": "decisions.md", "line": 1}
        with patch("sys.argv", ["verify", "--cwd", "/tmp", "--dry-run"]), \
                patch("sys.stdin", io.StringIO(json.dumps(item))), \
                patch.object(verify, "request_body", return_value={"state": {}}), \
                patch.object(verify, "ask") as ask, contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(verify.main(), 0)
        ask.assert_not_called()


if __name__ == "__main__":
    unittest.main()
