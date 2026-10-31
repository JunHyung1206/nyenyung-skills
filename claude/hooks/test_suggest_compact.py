import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

HOOK = Path(__file__).with_name("suggest_compact.py")


def assistant(tokens, sidechain=False):
    usage = {"input_tokens": 2, "cache_read_input_tokens": tokens - 2, "cache_creation_input_tokens": 0,
             "output_tokens": 500}
    return {"type": "assistant", "isSidechain": sidechain, "message": {"role": "assistant", "usage": usage}}


class SuggestCompactHookTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.transcript = self.root / "session.jsonl"

    def tearDown(self):
        self.tmp.cleanup()

    def write(self, *records):
        self.transcript.write_text("".join(json.dumps(r) + "\n" for r in records), encoding="utf-8")

    def invoke(self, event=None):
        if event is None:
            event = json.dumps({"session_id": "s1", "transcript_path": str(self.transcript)})
        result = subprocess.run([sys.executable, str(HOOK)], input=event, text=True, capture_output=True,
                                env={**os.environ, "TMPDIR": str(self.root)})
        self.assertEqual(result.returncode, 0, result.stderr)
        return result.stdout

    def context(self, stdout):
        return json.loads(stdout)["hookSpecificOutput"]["additionalContext"]

    def test_small_context_stays_silent(self):
        self.write(assistant(150_000))
        self.assertEqual(self.invoke(), "")

    def test_notifies_once_per_interval_and_again_after_compaction(self):
        self.write(assistant(210_000))
        self.assertIn("약 210k", self.context(self.invoke()))
        self.write(assistant(250_000))
        self.assertEqual(self.invoke(), "")
        self.write(assistant(310_000))
        self.assertIn("약 310k", self.context(self.invoke()))
        self.write(assistant(250_000))
        self.assertEqual(self.invoke(), "")
        self.write(assistant(320_000))
        self.assertEqual(self.invoke(), "")
        self.write(assistant(40_000))
        self.assertEqual(self.invoke(), "")
        self.write(assistant(205_000))
        self.assertIn("약 205k", self.context(self.invoke()))

    def test_latest_main_conversation_usage_is_used(self):
        self.write(assistant(250_000), {"type": "user", "message": {"role": "user"}}, assistant(10_000, sidechain=True))
        self.assertIn("약 250k", self.context(self.invoke()))

    def test_sessions_are_tracked_separately(self):
        self.write(assistant(210_000))
        self.assertNotEqual(self.invoke(), "")
        other = json.dumps({"session_id": "s2", "transcript_path": str(self.transcript)})
        self.assertNotEqual(self.invoke(other), "")

    def test_unreadable_input_does_not_block_prompt(self):
        self.transcript.write_text("{broken\n[]\n\"text\"\n", encoding="utf-8")
        missing = json.dumps({"session_id": "s1", "transcript_path": str(self.root / "missing.jsonl")})
        nul = json.dumps({"session_id": "s1", "transcript_path": "bad\u0000path"})
        for event in ("{", "null", "[]", "{}", missing, nul, None):
            with self.subTest(event=event):
                self.assertEqual(self.invoke(event), "")


if __name__ == "__main__":
    unittest.main()
