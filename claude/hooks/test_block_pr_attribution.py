import json
from pathlib import Path
import shlex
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

    def test_checks_stdin_body_but_ignores_shell_comments(self):
        result = self.run_hook(f"gh pr edit 1 --body-file - <<'EOF'\n# {PHRASE}\nEOF\n")
        self.assertEqual(result.returncode, 2)
        result = self.run_hook(f"gh pr edit 1 --body clean # --body {shlex.quote(PHRASE)}")
        self.assertEqual(result.returncode, 0)

    def test_blocks_inline_body_in_quoted_command_substitution(self):
        result = self.run_hook(f'url="$(gh pr create --title name --body {shlex.quote(PHRASE)})"')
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

    def test_blocks_phrase_in_body_file_inside_command_substitution(self):
        with tempfile.TemporaryDirectory() as tmp:
            body = Path(tmp) / "body.md"
            body.write_text(PHRASE, encoding="utf-8")
            for command in ("URL=$(gh pr create --base develop --body-file {})",
                            "gh pr create --body-file {}; echo done",
                            "gh pr create --body-file {}&& echo done"):
                with self.subTest(command=command):
                    self.assertEqual(self.run_hook(command.format(body)).returncode, 2)

    def test_preserves_quoted_parenthesis_in_filename(self):
        with tempfile.TemporaryDirectory() as tmp:
            body = Path(tmp) / "body (draft)"
            body.write_text(PHRASE, encoding="utf-8")
            filename = shlex.quote(str(body))
            for command in ("gh pr create --body-file {}", "URL=$(gh pr create --body-file {})"):
                with self.subTest(command=command):
                    self.assertEqual(self.run_hook(command.format(filename)).returncode, 2)

    def test_blocks_phrase_sent_through_gh_api(self):
        with tempfile.TemporaryDirectory() as tmp:
            body = Path(tmp) / "body.md"
            body.write_text(PHRASE, encoding="utf-8")
            payload = Path(tmp) / "payload.json"
            payload.write_text(json.dumps({"title": "t", "body": PHRASE}), encoding="utf-8")
            for command in ("gh api -X PATCH repos/o/r/pulls/668 -F body=@{body}",
                            "gh api repos/o/r/pulls --field body=@{body} -f title=t",
                            "gh api -X POST repos/o/r/pulls --input {payload}",
                            "gh api -X PATCH repos/o/r/pulls/1 -f body='" + PHRASE + "'",
                            "gh api graphql -f query='mutation {{ updatePullRequest(input: {{body: \"" + PHRASE + "\"}}) {{ clientMutationId }} }}'"):
                with self.subTest(command=command):
                    self.assertEqual(self.run_hook(command.format(body=body, payload=payload)).returncode, 2)

    def test_allows_clean_gh_api_pr_body_and_unrelated_api_calls(self):
        with tempfile.TemporaryDirectory() as tmp:
            body = Path(tmp) / "body.md"
            body.write_text("본문만", encoding="utf-8")
            self.assertEqual(self.run_hook("gh api -X PATCH repos/o/r/pulls/1 -F body=@{}".format(body)).returncode, 0)
        self.assertEqual(self.run_hook("gh api repos/o/r/issues -f body='{}'".format(PHRASE)).returncode, 0)

    def test_allows_pr_reads_comments_and_text_outside_the_body(self):
        phrase = shlex.quote(PHRASE)
        for command in (
            f"gh api -X GET repos/o/r/pulls -f body={phrase}",
            f"gh api repos/o/r/pulls/1/comments -f body={phrase}",
            f"gh api repos/o/r/pulls/1\necho {phrase}",
            f"gh api repos/o/r/pulls -f title={phrase} -f body=clean",
            f"gh pr create --title {phrase} --body clean; echo {phrase}",
        ):
            with self.subTest(command=command):
                self.assertEqual(self.run_hook(command).returncode, 0)

    def test_checks_only_body_in_rest_input_and_handles_equals_options(self):
        with tempfile.TemporaryDirectory() as tmp:
            body = Path(tmp) / "body (draft)"
            body.write_text(PHRASE, encoding="utf-8")
            field = shlex.quote(f"body=@{body}")
            result = self.run_hook(f"gh api --method=PATCH repos/o/r/pulls/1 --field={field}")
            self.assertEqual(result.returncode, 2)

            payload = Path(tmp) / "payload.json"
            payload.write_text(json.dumps({"title": PHRASE, "body": "clean"}), encoding="utf-8")
            self.assertEqual(self.run_hook(f"gh api repos/o/r/pulls -X POST --input={payload}").returncode, 0)

    def test_checks_only_the_pr_mutation_in_graphql(self):
        clean_pr = 'updatePullRequest(input: {body: "clean"}) { clientMutationId }'
        comment = f'addComment(input: {{body: "{PHRASE}"}}) {{ clientMutationId }}'
        pr = f'updatePullRequest(input: {{body: """{PHRASE}"""}}) {{ clientMutationId }}'
        for mutation, expected in ((clean_pr + " " + comment, 0), (pr, 2)):
            with self.subTest(mutation=mutation):
                query = shlex.quote("query=mutation { " + mutation + " }")
                self.assertEqual(self.run_hook(f"gh api graphql -f {query}").returncode, expected)

        variable_query = shlex.quote(
            "query=mutation M($input: UpdatePullRequestInput!) { updatePullRequest(input: $input) { clientMutationId } }"
        )
        body_arg = shlex.quote(f"input[body]={PHRASE}")
        result = self.run_hook(f"gh api graphql -f {variable_query} -F 'input[pullRequestId]=id' -F {body_arg}")
        self.assertEqual(result.returncode, 2)

        read_with_comment = shlex.quote(f"query=query {{ viewer {{ login }} }} # {pr}")
        self.assertEqual(self.run_hook(f"gh api graphql -f {read_with_comment}").returncode, 0)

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
