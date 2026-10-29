import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "skills" / "project-context" / "scripts"))
from resolve_project import resolve_project

HOOK = Path(__file__).with_name("load_knowledge.py")


class KnowledgeHookTests(unittest.TestCase):
    def invoke(self, event, codex_home):
        return subprocess.run([sys.executable, str(HOOK)], input=event, text=True, capture_output=True,
                              env={**os.environ, "CODEX_HOME": str(codex_home)})

    def test_invalid_or_non_object_input_does_not_block_startup(self):
        with tempfile.TemporaryDirectory() as tmp:
            for event in ("{", "null", "[]", '"text"'):
                with self.subTest(event=event):
                    result = self.invoke(event, tmp)
                    self.assertEqual(result.returncode, 0, result.stderr)
                    self.assertEqual(result.stdout, "")

    def test_non_git_checkout_still_provides_transcript(self):
        with tempfile.TemporaryDirectory() as tmp:
            event = {"cwd": tmp, "transcript_path": "/tmp/session.jsonl"}
            result = self.invoke(json.dumps(event), tmp)
            self.assertEqual(result.returncode, 0, result.stderr)
            context = json.loads(result.stdout)["hookSpecificOutput"]["additionalContext"]
            self.assertIn("/tmp/session.jsonl", context)

    def test_existing_records_are_loaded_and_corrupt_record_is_skipped(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            repo = root / "repo"
            repo.mkdir()
            subprocess.run(["git", "init", "-q", str(repo)], check=True)
            codex_home = root / "codex"
            memory = resolve_project(repo, codex_home / "project-context")
            knowledge = Path(memory["memory_dir"]) / "knowledge"
            knowledge.mkdir(parents=True)
            (knowledge / "decisions.md").write_text("사용자가 확정한 결정", encoding="utf-8")
            (knowledge / "pitfalls.md").write_bytes(b"\xff")
            result = self.invoke(json.dumps({"cwd": str(repo)}), codex_home)
            self.assertEqual(result.returncode, 0, result.stderr)
            context = json.loads(result.stdout)["hookSpecificOutput"]["additionalContext"]
            self.assertIn("사용자가 확정한 결정", context)
            self.assertNotIn("pitfalls.md", context)


if __name__ == "__main__":
    unittest.main()
