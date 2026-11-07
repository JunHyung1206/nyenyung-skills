from pathlib import Path
import tempfile
import unittest
import xml.etree.ElementTree as ET

from svg_diagram import Diagram

NS = "{http://www.w3.org/2000/svg}"


class SaveTest(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.path = Path(directory.name) / "주제 - 내용.svg"

    def diagram(self, text):
        d = Diagram(height=120)
        d.box(28, 20, 300, 64, [text])
        return d

    def test_existing_file_is_not_overwritten_without_flag(self):
        self.path.write_text("기존 첨부", encoding="utf-8")
        with self.assertRaises(FileExistsError):
            self.diagram("새 그림").save(str(self.path))
        self.assertEqual(self.path.read_text(encoding="utf-8"), "기존 첨부")

    def test_overwrite_flag_replaces_file(self):
        self.path.write_text("기존 첨부", encoding="utf-8")
        self.diagram("새 그림").save(str(self.path), overwrite=True)
        self.assertIn("새 그림", self.path.read_text(encoding="utf-8"))


class OverflowTest(unittest.TestCase):
    def test_text_that_fits_passes_and_one_more_character_fails(self):
        # 한글 15px 한 글자는 15px로 계산하고 상자 좌우 여백은 24px이다.
        Diagram(height=200).box(0, 0, 10 * 15 + 24, 40, ["가" * 10])
        with self.assertRaises(ValueError):
            Diagram(height=200).box(0, 0, 10 * 15 + 24, 40, ["가" * 11])

    def test_box_height_must_fit_its_lines(self):
        lines = ["첫 줄", "둘째 줄", "셋째 줄"]
        Diagram(height=200).box(0, 0, 200, 3 * 15 * 1.45 + 8, lines)
        with self.assertRaises(ValueError):
            Diagram(height=200).box(0, 0, 200, 3 * 15 * 1.45 + 7, lines)

    def test_box_must_stay_inside_canvas(self):
        Diagram(height=100).box(860, 36, 100, 64, ["끝"])
        for x, y in [(861, 36), (860, 37), (-1, 0), (0, -1)]:
            with self.assertRaises(ValueError):
                Diagram(height=100).box(x, y, 100, 64, ["끝"])

    def test_label_and_value_accept_short_names_and_reject_sentences(self):
        d = Diagram(height=100)
        d.label(28, 28, "지금 · 3단계")
        d.value(200, 28, "1초")
        self.assertIn("지금 · 3단계", d.svg())
        self.assertIn("1초", d.svg())
        with self.assertRaises(ValueError):
            Diagram(height=100).label(28, 28, "제목 아래 붙이던 부제처럼 길게 설명하는 문장은 넣지 않는다")
        with self.assertRaises(ValueError):
            Diagram(height=100).value(28, 28, "지연은 느끼지만 생각이 끊기지 않는 선이다")


class SvgTest(unittest.TestCase):
    def test_output_is_valid_xml_and_keeps_special_characters(self):
        d = Diagram(height=120)
        d.box(28, 20, 300, 64, ["A & B", "x < y"])
        texts = [t.text for t in ET.fromstring(d.svg()).iter(NS + "text")]
        self.assertEqual(texts, ["A & B", "x < y"])


if __name__ == "__main__":
    unittest.main()
