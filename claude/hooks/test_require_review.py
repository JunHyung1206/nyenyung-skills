import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

HOOK = Path(__file__).with_name("require_review.py")


def human(text="고쳐 줘"):
    return {"type": "user", "origin": {"kind": "human"}, "message": {"role": "user", "content": text}}


def tool_result():
    return {"type": "user", "message": {"role": "user", "content": [{"type": "tool_result", "content": "ok"}]}}


def notification(text="<task-notification>done</task-notification>"):
    return {"type": "user", "isMeta": True, "origin": {"kind": "peer"}, "message": {"role": "user", "content": text}}


def use(name, sidechain=False, **inputs):
    return {"type": "assistant", "isSidechain": sidechain,
            "message": {"role": "assistant", "content": [{"type": "tool_use", "name": name, "input": inputs}]}}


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

    def run_hook(self, *records, event=None):
        self.transcript.write_text("".join(json.dumps(r) + "\n" for r in records), encoding="utf-8")
        if event is None:
            event = {"transcript_path": str(self.transcript), "cwd": str(self.project), "stop_hook_active": False}
        payload = event if isinstance(event, str) else json.dumps(event)
        result = subprocess.run([sys.executable, str(HOOK)], input=payload, text=True, capture_output=True)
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
                                   use("Agent", subagent_type=reviewer), tool_result(),
                                   use("Edit", file_path=self.code()), tool_result())

    def test_other_agent_does_not_count_as_review(self):
        self.assert_blocks(human(), use("Edit", file_path=self.code()), use("Agent", subagent_type="Explore"),
                           use("Agent"))

    def test_review_from_earlier_turn_does_not_cover_new_edit(self):
        self.assert_blocks(human(), use("Edit", file_path=self.code()), use("Agent", subagent_type="work-reviewer"),
                           human("하나 더 바꿔 줘"), use("Edit", file_path=self.code()))

    def test_review_before_edit_in_same_turn_does_not_count(self):
        self.assert_blocks(human(), use("Agent", subagent_type="work-reviewer"), use("Edit", file_path=self.code()))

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
        self.assert_passes(human(), use("Edit", file_path=self.code()), use("Agent", subagent_type="work-reviewer"),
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
