import importlib.util
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

spec = importlib.util.spec_from_file_location("writing_review", Path(__file__).with_name("review_writing.py"))
writing = importlib.util.module_from_spec(spec)
spec.loader.exec_module(writing)


class WritingReviewTests(unittest.TestCase):
    def test_existing_unfinished_draft_is_sent_without_rewriting(self):
        with tempfile.TemporaryDirectory() as tmp:
            draft = Path(tmp) / "draft.md"
            original = "## 장기 설계\n위치를 Piece에 넣었는데...\n"
            draft.write_text(original)
            with patch("sys.argv", ["review_writing.py", "--draft", str(draft), "--context", "미완성 설계 회고"]), \
                    patch.object(writing, "run_review", return_value=0) as review:
                self.assertEqual(writing.main(), 0)
            cwd, prompt = review.call_args.args
            self.assertEqual(cwd, draft.parent.resolve())
            self.assertIn(original, prompt)
            self.assertIn("미완성 설계 회고", prompt)
            self.assertIn(writing.STANDARDS.read_text(), prompt)
            self.assertEqual(draft.read_text(), original)
            # 긴 자료는 태그로 감싸 앞에 두고, 리뷰 지시는 자료 뒤에 둔다
            draft_block = prompt[prompt.index("<draft"):prompt.index("</draft>")]
            self.assertIn(original, draft_block)
            context_block = prompt[prompt.index("<context>"):prompt.index("</context>")]
            self.assertIn("미완성 설계 회고", context_block)
            standards_block = prompt[prompt.index("<review_standards>"):prompt.index("</review_standards>")]
            self.assertIn(writing.STANDARDS.read_text(), standards_block)
            self.assertGreater(prompt.index("독립 글 리뷰어"), prompt.index("</draft>"))

    def test_review_failure_is_not_reported_as_success(self):
        with tempfile.TemporaryDirectory() as tmp:
            draft = Path(tmp) / "draft.md"
            draft.write_text("초안")
            with patch("sys.argv", ["review_writing.py", "--draft", str(draft), "--context", "경험 글"]), \
                    patch.object(writing, "run_review", return_value=7):
                self.assertEqual(writing.main(), 7)


if __name__ == "__main__":
    unittest.main()
