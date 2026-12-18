import subprocess
import sys
import unittest
from pathlib import Path

SCRIPT = Path(__file__).with_name("contrast.py")


def run(*colors):
    return subprocess.run([sys.executable, str(SCRIPT), *colors], capture_output=True, text=True)


class ContrastTest(unittest.TestCase):
    def test_lightest_passing_gray_on_white(self):
        self.assertEqual(run("767676", "FFFFFF").stdout.strip(), "767676 / FFFFFF: 4.54:1 통과")

    def test_one_step_lighter_gray_does_not_pass(self):
        self.assertEqual(run("777777", "FFFFFF").stdout.strip(), "777777 / FFFFFF: 4.47:1 큰 글자만 통과")

    def test_value_just_under_threshold_is_not_rounded_up_to_pass(self):
        # 727272 / F7F7F7 은 4.4904:1 이다.
        self.assertEqual(run("727272", "F7F7F7").stdout.strip(), "727272 / F7F7F7: 4.49:1 큰 글자만 통과")

    def test_gray_background_moves_the_threshold(self):
        lines = run("767676", "F7F7F7", "#717171", "#F7F7F7").stdout.splitlines()
        self.assertEqual(lines, ["767676 / F7F7F7: 4.23:1 큰 글자만 통과", "#717171 / #F7F7F7: 4.55:1 통과"])

    def test_below_three_fails(self):
        self.assertEqual(run("999999", "FFFFFF").stdout.strip(), "999999 / FFFFFF: 2.84:1 실패")

    def test_order_of_text_and_background_does_not_matter(self):
        self.assertIn("18.88:1 통과", run("FFFFFF", "111111").stdout)

    def test_odd_number_of_colors_shows_usage(self):
        result = run("767676")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("contrast.py", result.stderr)

    def test_bad_hex_is_reported_without_traceback(self):
        for bad in ("zzzzzz", "fff"):
            result = run(bad, "FFFFFF")
            self.assertNotEqual(result.returncode, 0)
            self.assertEqual(result.stderr.strip(), f"6자리 hex가 아닙니다: {bad}")


if __name__ == "__main__":
    unittest.main()
