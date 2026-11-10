import contextlib
import io
import itertools
import json
from pathlib import Path
import tempfile
import unittest

from measure_procedures import measure_claude, measure_codex, measure_sessions, print_sessions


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

    def test_sessions_report_context_growth_and_how_the_user_steered(self):
        tool_ids = itertools.count()

        def call(message_id, context, *tools):
            content = [{"type": "tool_use", "id": "tool-{}".format(next(tool_ids)), "name": name, "input": tool_input}
                       for name, tool_input in tools]
            return {"type": "assistant", "message": {"id": message_id, "content": content,
                                                     "usage": {"cache_read_input_tokens": context, "output_tokens": 1}}}

        def typed(uuid, text, origin=None):
            return {"type": "user", "uuid": uuid, "message": {"content": text}, **({"origin": {"kind": origin}} if origin else {})}

        def queued(uuid, kind, prompt):
            return {"type": "attachment", "uuid": uuid,
                    "attachment": {"type": "queued_command", "origin": {"kind": kind}, "prompt": prompt}}

        shared = [typed("u1", "구현해 줘"),
                  call("m1", 250_000, ("Edit", {"file_path": "/repo/src/a.py"})),
                  # 같은 응답이 content block마다 다른 레코드로 나뉜다.
                  call("m1", 250_000, ("Agent", {"subagent_type": "work-reviewer"})),
                  {"type": "user", "message": {"content": [{"type": "tool_result", "content": "리뷰 결과"}]}},
                  # 작업 중에 보낸 사용자 메시지는 턴을 나누고, 하네스가 넣은 알림은 나누지 않는다.
                  # 앱은 붙여넣기 같은 맥락 태그를 사용자 메시지 앞에 붙인다.
                  queued("q1", "human", "<pasted_content id=\"1\">로그</pasted_content>범위는 a.py만"),
                  call("m2", 350_000, ("AskUserQuestion", {})),
                  # 하네스가 만든 레코드는 두 호출 사이에 있어도 턴을 나누지 않는다.
                  queued("q2", "task-notification", "작업 끝"),
                  typed("u5", "<command-name>/compact</command-name>"),
                  call("m5", 100_000),
                  typed("u2", "<system-reminder>알림</system-reminder><pasted_content id=\"2\">오류</pasted_content>", "human"),
                  {"type": "system", "uuid": "c1", "compactMetadata": {"trigger": "auto", "preTokens": 350_000}},
                  {"type": "user", "isCompactSummary": True, "uuid": "u3", "message": {"content": "요약"}},
                  {"type": "user", "uuid": "u4", "message": {"content": "[Request interrupted by user]"}}]
        projects = self.root / "projects"
        write(projects / "-Users-me-shop" / "a.jsonl", *shared,
              call("m3", 50_000, ("Edit", {"file_path": "/repo/notes.md"})),
              call("side", 900_000) | {"isSidechain": True})
        # fork는 앞부분을 그대로 복사한 뒤 자기 호출을 잇는다.
        write(projects / "-Users-me-shop" / "b-fork.jsonl", *shared, call("m4", 60_000))
        write(projects / "-Users-me-source-agent-harness" / "c.jsonl", typed("u9", "하네스"), call("m9", 999_000))

        sessions = measure_sessions(projects, 0, "agent-harness")

        row, fork = sessions
        self.assertEqual(row["contexts"], [250_000, 350_000, 100_000, 50_000])
        self.assertEqual(row["turn_calls"], [1, 2, 1])
        self.assertEqual(row["compactions"], [("auto", 350_000)])
        self.assertEqual(dict(row["agents"]), {"work-reviewer": 1})
        self.assertEqual((row["questions"], row["code_edits"], row["interrupts"], row["denials"]), (1, 1, 1, 0))
        # 복사된 앞부분의 호출·압축·중단·사용자 메시지는 fork 쪽에 다시 세지 않는다.
        self.assertEqual((fork["contexts"], fork["turn_calls"], fork["compactions"], fork["interrupts"]),
                         ([60_000], [1], [], 0))
        self.assertEqual((dict(fork["agents"]), fork["questions"], fork["code_edits"]), ({}, 0, 0))

        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            print_sessions(sessions)
        report = output.getvalue()
        self.assertIn("(2 main sessions, 5 calls)", report)
        self.assertIn("above 200k: 25%", report)  # (50k + 150k) / 810k
        self.assertIn("above 300k: 6%", report)
        self.assertIn("sessions over 300k: 1", report)
        self.assertIn("compactions (auto): 1, median size before 350,000", report)
        self.assertIn("calls per user message: median 1, p90 2, max 2", report)
        self.assertIn("user messages followed by over 100 calls: 0 of 4", report)
        self.assertIn("interrupts 1, denied tool calls 0, questions asked 1", report)
        self.assertIn("sessions that edited code: 1; with work-reviewer 1, code-reviewer 0, distiller 0", report)

    def test_no_sessions_prints_only_the_heading(self):
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            print_sessions([])
        self.assertEqual(output.getvalue().strip(), "## Session length (0 main sessions, 0 calls)")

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
