import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

HOOK = Path(__file__).with_name("guard_install_path.py")


class GuardInstallPathTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.home = Path(self.tmp.name)
        self.install = self.home / "source" / "agent-harness"
        self.worktree = self.install / ".claude" / "worktrees" / "topic"
        (self.install / "skills" / "note").mkdir(parents=True)
        self.worktree.mkdir(parents=True)
        self.other = self.home / "source" / "product"
        self.other.mkdir(parents=True)

    def tearDown(self):
        self.tmp.cleanup()

    def run_hook(self, tool_input, cwd=None):
        event = {"tool_name": "x", "tool_input": tool_input, "cwd": str(cwd or self.install)}
        env = dict(os.environ, HOME=str(self.home))
        return subprocess.run([sys.executable, str(HOOK)], input=json.dumps(event), text=True, capture_output=True, env=env)

    def assertBlocked(self, result):
        self.assertEqual(result.returncode, 2)
        self.assertIn("worktree", result.stderr)

    def test_blocks_edit_and_write_in_install_checkout(self):
        self.assertBlocked(self.run_hook({"file_path": str(self.install / "AGENTS.md")}))
        self.assertBlocked(self.run_hook({"file_path": str(self.install / "skills" / "note" / "NEW.md")}))
        self.assertBlocked(self.run_hook({"notebook_path": str(self.install / "a.ipynb")}))

    def test_blocks_edit_through_installed_symlink(self):
        linked = self.home / ".claude" / "skills"
        linked.mkdir(parents=True)
        (linked / "note").symlink_to(self.install / "skills" / "note")
        self.assertBlocked(self.run_hook({"file_path": str(linked / "note" / "SKILL.md")}))

    def test_allows_edit_in_worktree_and_other_projects(self):
        self.assertEqual(self.run_hook({"file_path": str(self.worktree / "AGENTS.md")}).returncode, 0)
        self.assertEqual(self.run_hook({"file_path": str(self.other / "app.py")}).returncode, 0)
        self.assertEqual(self.run_hook({"file_path": str(self.home / "source" / "agent-harness-copy" / "x")}).returncode, 0)

    def test_blocks_branch_changes_in_install_checkout(self):
        for command in ("git checkout -b feat/x", "git switch -c fix/y", "git checkout feat/x",
                        "git checkout -- AGENTS.md", "git checkout main -- AGENTS.md",
                        "git status && git switch feat/x"):
            with self.subTest(command=command):
                self.assertBlocked(self.run_hook({"command": command}))

    def test_follows_cd_and_git_dash_c_into_install_checkout(self):
        self.assertBlocked(self.run_hook({"command": f"cd {self.install} && git checkout -b feat/x"}, cwd=self.other))
        self.assertBlocked(self.run_hook({"command": "cd ~/source/agent-harness; git switch feat/x"}, cwd=self.other))
        self.assertBlocked(self.run_hook({"command": f"git -C {self.install} checkout feat/x"}, cwd=self.other))
        self.assertBlocked(self.run_hook({"command": 'git -C "$HOME/source/agent-harness" switch feat/x'}, cwd=self.other))
        self.assertBlocked(self.run_hook({"command": 'cd "$HOME/source/agent-harness" && git switch feat/x'}, cwd=self.other))
        self.assertBlocked(self.run_hook({"command": "cd -- ~/source/agent-harness && git switch feat/x"}, cwd=self.other))

    def test_sees_git_global_options_and_subshell_scope(self):
        for command in ("git --no-pager switch feat/x", "git -c core.pager=cat checkout -b feat/x",
                        "(cd /tmp); git switch feat/x", f"(cd {self.worktree}) && git checkout feat/x"):
            with self.subTest(command=command):
                self.assertBlocked(self.run_hook({"command": command}))
        self.assertEqual(self.run_hook({"command": f"(cd {self.worktree} && git switch -c feat/x)"}).returncode, 0)

    def test_reads_past_shell_comments(self):
        self.assertBlocked(self.run_hook({"command": "# Don't edit here\ngit switch feat/x"}))
        self.assertEqual(self.run_hook({"command": "git switch main # 복귀"}).returncode, 0)
        self.assertBlocked(self.run_hook({"command": "git commit -m 'fix #3' && git switch feat/x"}))
        self.assertBlocked(self.run_hook({"command": 'git commit -m "fix #3" && git switch feat/x'}))

    def test_message_points_to_a_worktree_of_the_install_checkout(self):
        result = self.run_hook({"file_path": str(self.install / "AGENTS.md")}, cwd=self.other)
        self.assertIn(f"git -C {self.install.resolve()} worktree add", result.stderr)

    def test_allows_returning_to_main_and_branch_work_elsewhere(self):
        allowed = [
            ("git switch main", self.install),
            ("git checkout -q main && git pull --ff-only", self.install),
            ("git worktree add -b feat/x .claude/worktrees/x main", self.install),
            ("git checkout -b feat/x", self.worktree),
            (f"cd {self.worktree} && git switch -c feat/x", self.install),
            ("cd .claude/worktrees/topic && git checkout -b feat/x", self.install),
            (f"git -C {self.worktree} checkout feat/x", self.install),
            ("git checkout -b feat/x", self.other),
            ("echo git checkout -b feat/x", self.install),
        ]
        for command, cwd in allowed:
            with self.subTest(command=command):
                self.assertEqual(self.run_hook({"command": command}, cwd=cwd).returncode, 0)

    def test_ignores_unreadable_input(self):
        env = dict(os.environ, HOME=str(self.home))
        result = subprocess.run([sys.executable, str(HOOK)], input="not json", text=True, capture_output=True, env=env)
        self.assertEqual(result.returncode, 0)


if __name__ == "__main__":
    unittest.main()
