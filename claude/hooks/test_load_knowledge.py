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

    def test_records_over_the_limit_keep_headlines_of_the_newest_entries_and_say_what_was_left_out(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo, codex_home, knowledge = self.knowledge_dir(Path(tmp))
            pitfalls = ["- 교정 {:02d}: {}끝".format(i, "가" * 380) for i in range(60)]
            decisions = ["- 결정 {:02d}: {}끝".format(i, "나" * 380) for i in range(90)]
            (knowledge / "pitfalls.md").write_text("# Pitfalls\n\n" + "\n".join(pitfalls), encoding="utf-8")
            (knowledge / "decisions.md").write_text("# Decisions\n\n" + "\n".join(decisions), encoding="utf-8")

            context = self.context(repo, codex_home)

            self.assertLessEqual(len(context), 6_000)
            self.assertIn("/tmp/session.jsonl", context)
            self.assertNotIn("끝", context)  # 긴 항목은 한 줄 요약으로 잘린다
            self.assertIn("\n" + pitfalls[-1][:111] + "…\n", context)  # 110자에서 자르고 줄임표를 붙인다
            for name, label, items in (("pitfalls.md", "교정", pitfalls), ("decisions.md", "결정", decisions)):
                kept = [i for i in range(len(items)) if "- {} {:02d}: ".format(label, i) in context]
                self.assertTrue(kept, name)
                # 실린 요약은 최근 항목이고, 파일에 적힌 순서를 지킨다.
                self.assertEqual(kept, list(range(len(items) - len(kept), len(items))), name)
                self.assertLess(context.index("{} {:02d}".format(label, kept[0])),
                                context.index("{} {:02d}".format(label, kept[-1])))
                self.assertIn("앞선 {}개는".format(len(items) - len(kept)), context)
                self.assertIn(str(knowledge / name), context)
            # 결정이 많아도 교정이 먼저 자리를 받는다.
            self.assertGreater(sum("- 교정 {:02d}: ".format(i) in context for i in range(60)), 15)
            self.assertGreater(sum("- 결정 {:02d}: ".format(i) in context for i in range(90)), 3)

    def test_records_within_the_distill_size_limits_load_every_headline(self):
        from knowledge_size import LIMITS
        with tempfile.TemporaryDirectory() as tmp:
            repo, codex_home, knowledge = self.knowledge_dir(Path(tmp))
            labels = {}
            for name, label in (("pitfalls.md", "교정"), ("decisions.md", "결정")):
                count, chars = LIMITS[name]
                prefix = "- {} ".format(label)
                items = [prefix + "{:02d}: ".format(i) for i in range(count)]
                items = [item + "가" * (chars - len(item)) for item in items]  # knowledge_size가 재는 길이가 상한과 같다
                (knowledge / name).write_text("# Title\n\n" + "\n".join(items), encoding="utf-8")
                labels[name] = [item[2:len(prefix) + 3] for item in items]

            context = self.context(repo, codex_home)

            self.assertNotIn("앞선", context)
            for name, names in labels.items():
                for label in names:
                    self.assertIn(label, context, name)
            self.assertLessEqual(len(context), 6_000)

    def test_pitfall_headline_keeps_situation_and_action_without_evidence(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo, codex_home, knowledge = self.knowledge_dir(Path(tmp))
            (knowledge / "pitfalls.md").write_text(
                '# Pitfalls\n\n- 상황: 예약 취소 구현 · 실수: DEFAULT에 맡김 → 할 일: status를 직접 넣는다 (교정: "깨져")',
                encoding="utf-8")
            (knowledge / "decisions.md").write_text(
                "# Decisions\n\n- 시간은 UTC로 저장한다 · 이유: 해외 확장 (사용자 결정: \"그렇게 해\")", encoding="utf-8")

            context = self.context(repo, codex_home)

            self.assertIn("- 상황: 예약 취소 구현 → status를 직접 넣는다\n", context)
            self.assertNotIn("DEFAULT에 맡김", context)
            self.assertNotIn("깨져", context)
            self.assertIn("- 시간은 UTC로 저장한다 · 이유: 해외 확장", context)
            self.assertNotIn("그렇게 해", context)

    def test_small_pitfalls_leave_their_room_to_decisions(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo, codex_home, knowledge = self.knowledge_dir(Path(tmp))
            decisions = ["- 결정 {:02d}: {}".format(i, "나" * 380) for i in range(90)]
            (knowledge / "pitfalls.md").write_text("# Pitfalls\n\n- 교정 하나", encoding="utf-8")
            (knowledge / "decisions.md").write_text("# Decisions\n\n" + "\n".join(decisions), encoding="utf-8")

            context = self.context(repo, codex_home)

            self.assertIn("- 교정 하나", context)
            self.assertNotIn("앞선 0개", context)
            self.assertGreater(sum("- 결정 {:02d}: ".format(i) in context for i in range(90)), 30)

    def test_continuation_lines_are_left_in_the_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo, codex_home, knowledge = self.knowledge_dir(Path(tmp))
            (knowledge / "pitfalls.md").write_text("- 최근 교정\n  이어지는 근거 " + "다" * 9000, encoding="utf-8")

            context = self.context(repo, codex_home)

            self.assertTrue(context.endswith("- 최근 교정"), context)
            self.assertNotIn("이어지는 근거", context)
            self.assertNotIn("앞선", context)

if __name__ == "__main__":
    unittest.main()
