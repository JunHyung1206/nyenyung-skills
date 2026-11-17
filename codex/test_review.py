import contextlib
import importlib.util
import io
from pathlib import Path
import subprocess
import sys
import unittest
from unittest.mock import patch

spec = importlib.util.spec_from_file_location("codex_review", Path(__file__).with_name("review.py"))
review = importlib.util.module_from_spec(spec)
spec.loader.exec_module(review)
ROOT = Path(__file__).resolve().parents[1]


class ReviewTests(unittest.TestCase):
    def invoke(self, extra, execute):
        with patch.object(sys, "argv", ["review.py", "--cwd", str(ROOT), "--request", "기존 동작을 유지한다", *extra]), \
                patch.object(review.subprocess, "run", side_effect=execute):
            return review.main()

    def test_working_tree_review_uses_separate_read_only_session_and_standards(self):
        real_run = subprocess.run
        captured = {}

        def execute(command, **kwargs):
            if command[0] != "codex":
                return real_run(command, **kwargs)
            captured.update(command=command, prompt=kwargs["input"])
            return subprocess.CompletedProcess(command, 0)

        self.assertEqual(self.invoke(["--uncommitted"], execute), 0)
        self.assertIn("--ignore-user-config", captured["command"])
        for feature in ("apps", "plugins", "hooks"):
            self.assertIn(feature, captured["command"])
        self.assertEqual(captured["command"][captured["command"].index("--sandbox") + 1], "read-only")
        # --ignore-user-config가 사용자 effort 설정도 버리므로 리뷰 effort를 직접 고정한다
        self.assertIn("-c", captured["command"])
        self.assertEqual(captured["command"][captured["command"].index("-c") + 1], "model_reasoning_effort=high")
        self.assertIn("untracked", captured["prompt"])
        self.assertIn("기존 동작을 유지한다", captured["prompt"])
        self.assertIn(review.STANDARDS.read_text(), captured["prompt"])
        # 요청과 기준은 태그로 감싸 앞에 두고, 리뷰 지시는 그 뒤에 둔다
        prompt = captured["prompt"]
        request_block = prompt[prompt.index("<request>"):prompt.index("</request>")]
        self.assertIn("기존 동작을 유지한다", request_block)
        standards_block = prompt[prompt.index("<review_standards>"):prompt.index("</review_standards>")]
        self.assertIn(review.STANDARDS.read_text(), standards_block)
        self.assertGreater(prompt.index("코드 리뷰어"), prompt.index("</review_standards>"))
        self.assertGreater(prompt.index("검토 범위: staged·unstaged·untracked"), prompt.index("</review_standards>"))

    def test_base_ref_is_resolved_to_commit_before_building_prompt(self):
        real_run = subprocess.run
        prompts = []

        def execute(command, **kwargs):
            if command[0] != "codex":
                return real_run(command, **kwargs)
            prompts.append(kwargs["input"])
            return subprocess.CompletedProcess(command, 0)

        self.assertEqual(self.invoke(["--base", "HEAD"], execute), 0)
        sha = real_run(["git", "rev-parse", "HEAD"], cwd=ROOT, capture_output=True, text=True, check=True).stdout.strip()
        self.assertIn(sha, prompts[0])

    def test_invalid_ref_never_starts_codex(self):
        real_run = subprocess.run
        commands = []

        def execute(command, **kwargs):
            commands.append(command[0])
            return real_run(command, **kwargs)

        with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
            self.invoke(["--base", "refs/heads/missing-review-test-ref"], execute)
        self.assertNotIn("codex", commands)

    def test_codex_failure_is_propagated(self):
        real_run = subprocess.run

        def execute(command, **kwargs):
            return subprocess.CompletedProcess(command, 7) if command[0] == "codex" else real_run(command, **kwargs)

        self.assertEqual(self.invoke(["--uncommitted"], execute), 7)

    def test_missing_codex_is_reported_as_failure(self):
        real_run = subprocess.run

        def execute(command, **kwargs):
            if command[0] == "codex":
                raise FileNotFoundError()
            return real_run(command, **kwargs)

        with contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(self.invoke(["--uncommitted"], execute), 1)


if __name__ == "__main__":
    unittest.main()
