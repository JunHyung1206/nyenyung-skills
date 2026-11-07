import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

HOOK = Path(__file__).with_name("block_pr_attribution.py")
PHRASE = "🤖 Generated with [Claude Code](https://claude.com/claude-code)"


class BlockPrAttributionTests(unittest.TestCase):
    def run_hook(self, command):
        event = json.dumps({"tool_name": "Bash", "tool_input": {"command": command}})
        return subprocess.run([sys.executable, str(HOOK)], input=event, text=True, capture_output=True)

    def test_blocks_phrase_in_inline_body(self):
        result = self.run_hook('gh pr create --title t --body "내용\n\n{}"'.format(PHRASE))
        self.assertEqual(result.returncode, 2)
        self.assertIn("Generated with", result.stderr)

    def test_blocks_phrase_in_heredoc_body(self):
        result = self.run_hook("gh pr create --title t --body \"$(cat <<'EOF'\n본문\n{}\nEOF\n)\"".format(PHRASE))
        self.assertEqual(result.returncode, 2)

    def test_blocks_phrase_in_body_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            body = Path(tmp) / "body.md"
            body.write_text("본문\n" + PHRASE, encoding="utf-8")
            result = self.run_hook("gh pr edit 3 --body-file {}".format(body))
        self.assertEqual(result.returncode, 2)

    def test_blocks_phrase_in_equals_form_body_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            body = Path(tmp) / "body.md"
            body.write_text(PHRASE, encoding="utf-8")
            result = self.run_hook("gh pr create --body-file={}".format(body))
        self.assertEqual(result.returncode, 2)

    def test_allows_clean_pr_body(self):
        self.assertEqual(self.run_hook('gh pr create --title t --body "본문만"').returncode, 0)

    def test_allows_clean_body_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            body = Path(tmp) / "body.md"
            body.write_text("본문만", encoding="utf-8")
            self.assertEqual(self.run_hook("gh pr create --body-file {}".format(body)).returncode, 0)

    def test_ignores_phrase_in_non_pr_command(self):
        self.assertEqual(self.run_hook('echo "{}"'.format(PHRASE)).returncode, 0)

    def test_missing_body_file_does_not_block(self):
        self.assertEqual(self.run_hook("gh pr create --body-file /nonexistent/body.md").returncode, 0)

    def test_malformed_input_does_not_block(self):
        result = subprocess.run([sys.executable, str(HOOK)], input="not json", text=True, capture_output=True)
        self.assertEqual(result.returncode, 0)


if __name__ == "__main__":
    unittest.main()
