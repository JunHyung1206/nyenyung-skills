from pathlib import Path
import tempfile
import unittest

from knowledge_size import report


class KnowledgeSizeTest(unittest.TestCase):
    def setUp(self):
        sandbox = tempfile.TemporaryDirectory()
        self.addCleanup(sandbox.cleanup)
        self.knowledge = Path(sandbox.name)

    def write(self, name, entries):
        (self.knowledge / name).write_text("# Title\n\n" + "\n".join(entries) + "\n", encoding="utf-8")

    def entry(self, length):
        return "- " + "가" * (length - 2)

    def test_limits_are_inclusive_for_each_file(self):
        # (파일, 개수 상한, 항목당 글자 상한): 사용자가 정한 값
        for name, max_entries, max_chars in (("decisions.md", 25, 300), ("pitfalls.md", 20, 400)):
            cases = (
                ([self.entry(max_chars)] * max_entries, "기준 안"),
                ([self.entry(10)] * (max_entries + 1), "압축 필요"),
                ([self.entry(max_chars + 1)], "압축 필요"),
            )
            for items, verdict in cases:
                with self.subTest(name=name, count=len(items), length=len(items[0])):
                    for other in ("decisions.md", "pitfalls.md"):
                        (self.knowledge / other).unlink(missing_ok=True)
                    self.write(name, items)
                    self.assertTrue(report(self.knowledge).endswith(verdict))

    def test_report_names_the_overflow(self):
        self.write("decisions.md", ["- 짧은 결정"] * 26)
        self.assertIn("decisions.md: 26개 항목(상한 25, 초과)", report(self.knowledge))

    def test_long_entry_is_listed_with_its_number_even_with_continuation_lines(self):
        self.write("decisions.md", ["- 짧은 결정", "- 긴 결정 " + "가" * 200, "  " + "나" * 200])
        result = report(self.knowledge)
        self.assertIn("300자 넘는 항목 1개", result)
        self.assertIn("  2번 ", result)
        self.assertTrue(result.endswith("압축 필요"))

    def test_missing_files_count_as_empty(self):
        self.assertTrue(report(self.knowledge).endswith("기준 안"))


if __name__ == "__main__":
    unittest.main()
