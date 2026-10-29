import contextlib
import io
import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

import run


def result_event(**changes):
    return json.dumps({"type": "result", "subtype": "success", "is_error": False,
                       "result": "작업을 마쳤습니다.", **changes})


class RunTests(unittest.TestCase):
    def test_spend_limit_is_an_error_even_with_success_subtype_and_final_text(self):
        parsed = run.parse(result_event(is_error=True, result="You've hit your monthly spend limit"))
        self.assertIn("spend limit", parsed["error"])

    def test_missing_final_event_and_empty_response_are_errors(self):
        for output in ('{"type":"system","subtype":"init"}', result_event(result="")):
            with self.subTest(output=output):
                self.assertTrue(run.parse(output)["error"])

    def test_tool_calls_are_checked_independently_of_successful_final_text(self):
        output = json.dumps({"type": "assistant", "message": {"content": [
            {"type": "tool_use", "name": "Skill", "input": {"skill": "plugin:domain-model"}},
            {"type": "tool_use", "name": "Agent", "input": {"subagent_type": "code-reviewer"}},
        ]}}) + "\n" + result_event()
        parsed = run.parse(output)
        self.assertFalse(parsed["error"])
        case = {"skills": {"required": ["domain-model"]}, "agents": {"forbidden": ["code-reviewer"]}}
        self.assertEqual(run.check_skills(case, parsed), ["code-reviewer 호출함"])

    def test_claiming_a_decision_was_saved_does_not_replace_file_evidence(self):
        case = {"knowledge": {"decisions.md": ["목록 API", "오래된"]}}
        parsed = run.parse(result_event(result="목록 API는 오래된 것부터라는 결정을 저장했습니다."))
        self.assertTrue(run.check_knowledge(case, parsed))
        parsed["knowledge"] = {"decisions.md": "목록 API는 오래된 것부터 보여준다."}
        self.assertEqual(run.check_knowledge(case, parsed), [])

    def test_eval_saves_knowledge_before_temp_cleanup_and_preserves_real_home(self):
        real_run = subprocess.run
        captured = {}
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            fixture = root / "fixture"
            fixture.mkdir()
            (fixture / "README.md").write_text("fixture", encoding="utf-8")
            real_home = root / "real-codex-home"
            real_home.mkdir()

            def execute(command, **kwargs):
                if command[0] != "claude":
                    return real_run(command, **kwargs)
                captured["command"] = command
                isolated_home = Path(kwargs["env"]["CODEX_HOME"])
                captured["isolated_home"] = isolated_home
                self.assertNotEqual(isolated_home, real_home)
                self.assertNotIn("CLAUDECODE", kwargs["env"])
                self.assertEqual(command[command.index("--add-dir") + 1], str(isolated_home))
                memory = run.resolve_project(kwargs["cwd"], isolated_home / "project-context")
                knowledge = Path(memory["memory_dir"]) / "knowledge"
                knowledge.mkdir(parents=True)
                (knowledge / "decisions.md").write_text("목록 API는 오래된 것부터 보여준다.", encoding="utf-8")
                (Path(kwargs["cwd"]) / "feature.txt").write_text("implemented", encoding="utf-8")
                return subprocess.CompletedProcess(command, 0, stdout=result_event(), stderr="warning")

            with patch.object(run, "EVALS", root), patch.dict(os.environ, {"CODEX_HOME": str(real_home), "CLAUDECODE": "1"}), \
                    patch.object(run.subprocess, "run", side_effect=execute):
                output, error, diff, knowledge = run.run_once({"prompt": "정렬해줘"}, None)
            self.assertFalse(error)
            self.assertFalse(run.parse(output)["error"])
            self.assertIn("feature.txt", diff)
            self.assertIn("오래된", knowledge["decisions.md"])
            self.assertFalse(captured["isolated_home"].exists())
            self.assertEqual(list(real_home.iterdir()), [])
            self.assertNotIn("Bash", captured["command"])
            self.assertTrue(any(value.startswith("Bash(python3 ") for value in captured["command"]))

    def test_runner_exit_status_rejects_errors_and_missing_knowledge(self):
        for output, error, knowledge, expected in [
            (result_event(is_error=True, result="사용 한도 초과"), "claude exited with 1", {}, 1),
            (result_event(), "timeout after 900s", {"decisions.md": "목록 API는 오래된 것부터 보여준다."}, 1),
            (result_event(), "", {}, 1),
            (result_event(), "", {"decisions.md": "목록 API는 오래된 것부터 보여준다."}, 0),
        ]:
            with self.subTest(expected=expected, output=output), tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp)
                (root / "fixture").mkdir()
                case = {"id": "decision", "prompt": "정렬해줘", "behavior": "기록", "pass": [], "fail": [],
                        "knowledge": {"decisions.md": ["목록 API", "오래된"]}}
                (root / "cases.json").write_text(json.dumps([case]), encoding="utf-8")
                with patch.object(run, "EVALS", root), patch("sys.argv", ["run.py", "-n", "1"]), \
                        patch.object(run, "run_once", return_value=(output, error, "", knowledge)), \
                        contextlib.redirect_stdout(io.StringIO()):
                    self.assertEqual(run.main(), expected)
                artifacts = list((root / "results").glob("*/*.knowledge.json"))
                self.assertEqual(json.loads(artifacts[0].read_text()), knowledge)
                if "사용 한도" in output:
                    summary = next((root / "results").glob("*/summary.md")).read_text()
                    self.assertIn("평가 불가 (실행 오류)", summary)
                    self.assertIn("사용 한도", next((root / "results").glob("*/*.error.txt")).read_text())
                if error:
                    self.assertIn(error, next((root / "results").glob("*/*.error.txt")).read_text())


if __name__ == "__main__":
    unittest.main()
