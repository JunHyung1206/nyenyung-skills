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

    def knowledge_dir(self, root):
        repo = root / "repo"
        repo.mkdir()
        subprocess.run(["git", "init", "-q", str(repo)], check=True)
        codex_home = root / "codex"
        knowledge = Path(resolve_project(repo, codex_home / "project-context")["memory_dir"]) / "knowledge"
        knowledge.mkdir(parents=True)
        return repo, codex_home, knowledge

    def context(self, repo, codex_home):
        result = self.invoke(json.dumps({"cwd": str(repo), "transcript_path": "/tmp/session.jsonl"}), codex_home)
        self.assertEqual(result.returncode, 0, result.stderr)
        return json.loads(result.stdout)["hookSpecificOutput"]["additionalContext"]

    def test_records_over_the_limit_keep_the_newest_whole_entries_and_say_what_was_left_out(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo, codex_home, knowledge = self.knowledge_dir(Path(tmp))
            pitfalls = ["- 교정 {:02d}: {}끝{:02d}".format(i, "가" * 380, i) for i in range(30)]
            decisions = ["- 결정 {:02d}: {}끝{:02d}".format(i, "나" * 380, i) for i in range(90)]
            (knowledge / "pitfalls.md").write_text("# Pitfalls\n\n" + "\n".join(pitfalls), encoding="utf-8")
            (knowledge / "decisions.md").write_text("# Decisions\n\n" + "\n".join(decisions), encoding="utf-8")

            context = self.context(repo, codex_home)

            # Claude Code는 10,000자를 넘는 hook 출력을 앞 2,000자 미리보기로 바꾼다.
            self.assertLess(len(context), 10_000)
            self.assertIn("/tmp/session.jsonl", context)
            for name, items in (("pitfalls.md", pitfalls), ("decisions.md", decisions)):
                kept = [item for item in items if item in context]
                self.assertTrue(kept, name)
                # 실린 항목은 잘리지 않은 최근 항목이고, 파일에 적힌 순서를 지킨다.
                self.assertEqual(kept, items[-len(kept):], name)
                self.assertNotIn(items[-len(kept) - 1][:12], context)
                self.assertIn("앞선 {}개는".format(len(items) - len(kept)), context)
                self.assertIn(str(knowledge / name), context)
            # 결정이 많아도 교정이 절반 넘게 실린다.
            self.assertGreater(sum(item in context for item in pitfalls), 10)
            self.assertGreater(sum(item in context for item in decisions), 3)

    def test_small_pitfalls_leave_their_room_to_decisions(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo, codex_home, knowledge = self.knowledge_dir(Path(tmp))
            decisions = ["- 결정 {:02d}: {}".format(i, "나" * 380) for i in range(90)]
            (knowledge / "pitfalls.md").write_text("# Pitfalls\n\n- 교정 하나", encoding="utf-8")
            (knowledge / "decisions.md").write_text("# Decisions\n\n" + "\n".join(decisions), encoding="utf-8")

            context = self.context(repo, codex_home)

            self.assertLess(len(context), 10_000)
            self.assertIn("# Pitfalls\n\n- 교정 하나", context)
            self.assertNotIn("앞선 0개", context)
            self.assertGreater(sum(item in context for item in decisions), 18)

    def test_entry_with_continuation_lines_is_kept_or_dropped_as_one(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo, codex_home, knowledge = self.knowledge_dir(Path(tmp))
            old = "- 오래된 교정\n  이어지는 줄 " + "다" * 9000
            (knowledge / "pitfalls.md").write_text(old + "\n- 최근 교정\n  이어지는 근거", encoding="utf-8")

            context = self.context(repo, codex_home)

            self.assertIn("- 최근 교정\n  이어지는 근거", context)
            self.assertNotIn("오래된 교정", context)
            self.assertNotIn("다다", context)
            self.assertIn("앞선 1개는", context)


if __name__ == "__main__":
    unittest.main()
