import tempfile
import unittest
from pathlib import Path

from check_note import check_file


class CheckNoteTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.vault = Path(self.tmp.name)
        (self.vault / "attachments").mkdir()

    def write(self, rel: str, content: str) -> Path:
        p = self.vault / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(content, encoding="utf-8")
        return p

    def test_catches_dataview_inline_equals_bug(self):
        p = self.write("예시.md", "# 예시\n\n배열 파라미터 `= ANY(?::bigint[])`를 쓴다.\n")
        errs = check_file(p, self.vault)
        self.assertTrue(any("Dataview" in e for e in errs), errs)

    def test_allows_safe_equals_inside_inline_code(self):
        p = self.write("예시.md", "# 예시\n\n배열 파라미터 `announcement_id = ANY(?::bigint[])`를 쓴다.\n")
        self.assertEqual(check_file(p, self.vault), [])

    def test_catches_em_dash_middle_dot_and_ai_phrases(self):
        p = self.write(
            "01 잘못된 노트.md",
            "---\ntitle: x\n---\n# 01 제목\n\n원문: 링크\n\n"
            "- 실패 모드 1 — 공고 내용 · 규칙\n"
            "- 응답 신선도가 다르다.\n"
            "---\n",
        )
        errs = check_file(p, self.vault)
        joined = "\n".join(errs)
        for keyword in ("번호 접두어", "YAML", "출처 줄", "실패 모드", "긴 대시", "가운뎃점", "응답 신선도", "수평 구분선"):
            self.assertIn(keyword, joined)

    def test_allows_middle_dot_inside_wikilink_and_code_fence(self):
        self.write("실패·재처리 전략.md", "# 실패 전략\n\n내용이다.\n")
        (self.vault / "attachments" / "그림.svg").write_text("<svg/>", encoding="utf-8")
        p = self.write(
            "정상 노트.md",
            "# 정상 노트\n\n관련 글 [[실패·재처리 전략]]을 본다.\n\n![[그림.svg]]\n\n```sql\n-- 주석 · — 실패 모드\nSELECT 1;\n```\n",
        )
        self.assertEqual(check_file(p, self.vault), [])

    def test_catches_long_paragraph_wall(self):
        long_para = "가" * 300
        p = self.write("긴문단.md", f"# 긴 문단\n\n{long_para}\n")
        errs = check_file(p, self.vault)
        self.assertTrue(any("너무 김" in e for e in errs), errs)

    def test_catches_broken_wikilink_and_missing_embed(self):
        p = self.write("링크검사.md", "# 링크 검사\n\n[[없는 노트]]\n\n![[없는 그림.svg]]\n")
        errs = check_file(p, self.vault)
        self.assertTrue(any("깨진 위키링크" in e for e in errs), errs)
        self.assertTrue(any("누락된 임베드" in e for e in errs), errs)

    def test_catches_translationese_sentence_patterns(self):
        p = self.write(
            "번역투.md",
            "# 번역투 검사\n\n"
            "원인은 두 구간 모두에 있었다.\n"
            "목표는 SQL을 1번으로 줄이는 데 있지 않고 고정하는 데 있었다.\n"
            "네 SQL을 하나로 합치지 않은 배경은 세 가지다.\n"
            "낡은 결과를 유지한 채 별도로 남아 현상을 발견했다.\n",
        )
        errs = check_file(p, self.vault)
        joined = "\n".join(errs)
        for keyword in ("빈 선언형 번역투", "는 데 있지 않고", "보고서 투", "관형사+영문 약어", "낡은 결과", "현상을 발견했다", "유지한 채", "별도로 남아"):
            self.assertIn(keyword, joined)

    def test_allows_natural_korean_sql_expressions(self):
        p = self.write("자연스러움.md", "# 자연스러운 문장\n\n한 SQL 안에서 JOIN으로 읽고, SQL 4개로 고정했다.\n")
        self.assertEqual(check_file(p, self.vault), [])


if __name__ == "__main__":
    unittest.main()
