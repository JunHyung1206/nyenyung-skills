import json
from pathlib import Path
import tempfile
import unittest

from measure_procedures import measure_claude, measure_codex


def write(path, *rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(json.dumps(row) for row in rows) + "\nnot json\n", encoding="utf-8")


def reply(message_id, output, *tools):
    content = [{"type": "tool_use", "name": name, "input": tool_input} for name, tool_input in tools]
    return {"type": "assistant", "message": {"id": message_id, "content": content,
                                             "usage": {"output_tokens": output, "cache_read_input_tokens": 10}}}


class MeasureTest(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)

    def test_claude_counts_each_message_once_and_skips_harness_and_eval_sessions(self):
        projects = self.root / "projects"
        block = {"type": "attachment", "attachment": {"type": "hook_blocking_error", "blockingError": {"command": "stop-hook"}}}
        write(projects / "-Users-me-shop" / "a.jsonl",
              reply("m1", 5, ("Skill", {"skill": "obsidian-save"})), block)
        slash = {"type": "user", "isMeta": True, "message": {"content": [{"type": "text", "text": "Base directory for this skill: /Users/me/.claude/skills/note"}]}}
        write(projects / "-Users-me-shop" / "fork.jsonl", reply("m1", 5), reply("m2", 7), slash)
        write(projects / "-Users-me-shop" / "a" / "subagents" / "agent-1.jsonl", reply("s1", 3), reply("s1", 3))
        (projects / "-Users-me-shop" / "a" / "subagents" / "agent-1.meta.json").write_text('{"agentType": "work-reviewer"}')
        write(projects / "-Users-me-source-agent-harness" / "b.jsonl",
              reply("m3", 100, ("Read", {"file_path": "/x/skills/note/SKILL.md"})))
        write(projects / "-private-var-folders-x-roomescape" / "c.jsonl", reply("m4", 100))

        main, agents, blocks, skills = measure_claude(projects, 0, "agent-harness")

        self.assertEqual(main["output"], 12)
        self.assertEqual(dict(agents["work-reviewer"]), {"runs": 1, "output": 3, "context": 10})
        self.assertEqual(blocks, {"stop-hook": 1})
        self.assertEqual({name: len(ids) for name, ids in skills.items()}, {"obsidian-save": 1, "note": 1})

        everything = measure_claude(projects, 0, "")[0]
        self.assertEqual(everything["output"], 112)

    def test_codex_counts_skill_reads_from_tool_calls_outside_excluded_cwd(self):
        sessions = self.root / "sessions"
        read = {"payload": {"type": "function_call", "arguments": "sed -n 1,80p ~/.codex/skills/note/SKILL.md"}}
        mention = {"payload": {"type": "message", "content": "skills/writing-tone/SKILL.md"}}
        write(sessions / "2026" / "one.jsonl", {"payload": {"cwd": "/Users/me/shop"}}, read, mention)
        write(sessions / "2026" / "two.jsonl", {"payload": {"cwd": "/Users/me/source/agent-harness"}}, read)

        skills = measure_codex(sessions, 0, "agent-harness")

        self.assertEqual({name: len(ids) for name, ids in skills.items()}, {"note": 1})
        self.assertEqual(len(measure_codex(sessions, 0, "")["note"]), 2)


if __name__ == "__main__":
    unittest.main()
