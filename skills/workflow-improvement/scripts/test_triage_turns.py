import json
from pathlib import Path
import tempfile
import unittest

from triage_turns import classify, load_rules, rule_hit, turns


def user(uuid, content, **extra):
    return {"type": "user", "uuid": uuid, "message": {"role": "user", "content": content}, **extra}


def assistant(text):
    return {"type": "assistant", "message": {"role": "assistant", "content": [{"type": "text", "text": text}]}}


class TurnsTest(unittest.TestCase):
    def transcript(self, *records):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        path = Path(directory.name) / "session.jsonl"
        path.write_text("\n".join(json.dumps(record) for record in records) + "\nnot json\n")
        return list(turns(path))

    def test_pairs_human_message_with_latest_reply(self):
        found = self.transcript(
            user("1", "첫 요청"),
            assistant("초안"),
            assistant("수정한 결과"),
            user("2", "<system-reminder>x</system-reminder>그게 아니야"),
        )
        self.assertEqual([(t["claude_reply"], t["user_message"]) for t in found], [("수정한 결과", "그게 아니야")])

    def test_skips_non_human_records(self):
        found = self.transcript(
            assistant("결과"),
            user("1", [{"type": "tool_result", "content": "ok"}]),
            user("2", "meta", isMeta=True),
            user("3", "요약", isCompactSummary=True),
            user("4", "<local-command-caveat>x</local-command-caveat>"),
            user("5", "event", origin={"kind": "task-notification"}),
        )
        self.assertEqual(found, [])


class ClassifyTest(unittest.TestCase):
    def test_bands(self):
        self.assertEqual(classify({"corrects_claude": {"noul": 0.9}}), "flagged")
        self.assertEqual(classify({"corrects_claude": {"noul": 0.1}}), "clear")
        self.assertEqual(classify({"corrects_claude": {"noul": 0.5}}), "unsettled")


class RuleHitTest(unittest.TestCase):
    def answers(self, missed, restated):
        return {"missed_rule": {"noul": missed}, "restated_rule": {"noul": restated},
                "which_rule": {"choice": "Write replies in Korean."}}

    def test_prefers_missed_over_restated(self):
        self.assertEqual(rule_hit(self.answers(0.8, 0.9)), ("missed", "Write replies in Korean."))
        self.assertEqual(rule_hit(self.answers(0.5, 0.8)), ("restated", "Write replies in Korean."))
        self.assertIsNone(rule_hit(self.answers(0.5, 0.5)))


class LoadRulesTest(unittest.TestCase):
    def test_names_each_bullet_by_its_opening_words(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "AGENTS.md"
            long_rule = "Never push to any remote repository unless the user explicitly approves that specific remote action beforehand."
            path.write_text(f"# Rules\n\nIntro line.\n- Lead with the result.\n- {long_rule}\n")
            rules = load_rules([path])
        self.assertEqual(rules["Lead with the result."], "Lead with the result.")
        self.assertEqual(rules["Never push to any remote repository unless the user explicitly approves that…"], long_rule)
        self.assertEqual(len(rules), 2)


if __name__ == "__main__":
    unittest.main()
