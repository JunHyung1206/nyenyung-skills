import os
from pathlib import Path
import subprocess
import tempfile
import unittest

HOOKS = Path(__file__).resolve().parent
TOADZIP = "https://github.com/woowacourse-teams/2026-toadzip.git"
HARNESS = "git@github.com:JunHyung1206/nyenyung-skills.git"
SHA = "a" * 40
ZERO = "0" * 40


class RepoRuleGitHookTests(unittest.TestCase):
    """Run git with core.hooksPath pointing at this folder, the way the global install does."""

    def setUp(self):
        work = tempfile.TemporaryDirectory()
        self.addCleanup(work.cleanup)
        self.repo = Path(work.name)
        self.env = {**os.environ, "GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_NOSYSTEM": "1"}
        self.git("init", "-q", "-b", "develop")
        for key, value in (("core.hooksPath", str(HOOKS)), ("user.name", "t"), ("user.email", "t@example.com")):
            self.git("config", key, value)

    def git(self, *args, stdin=None):
        return subprocess.run(["git", *args], cwd=self.repo, env=self.env, input=stdin, text=True, capture_output=True)

    def commit(self, message):
        return self.git("commit", "-q", "--allow-empty", "-m", message)

    def pre_push(self, url, refs):
        return subprocess.run([str(HOOKS / "pre-push"), "origin", url], cwd=self.repo, env=self.env,
                              input=refs, text=True, capture_output=True)

    def test_toadzip_commit_title_follows_contributing(self):
        self.git("remote", "add", "origin", TOADZIP)
        for message in ("feat(auth): 카카오 로그인 콜백 추가 (#12)", "docs: 팀 브랜치 컨벤션 추가 (#21)",
                        "fix(ai-worker): 중복 주소 검증 (#18)\n\n본문", "Merge branch 'develop' into feat/1-a"):
            self.assertEqual(self.commit(message).returncode, 0, message)
        for message in ("feat(auth): 카카오 로그인 콜백 추가",            # 이슈 번호 없음
                        "feat(auth): 카카오 로그인 콜백을 추가한다 (#12)",  # 끝맺음
                        "feature: 카카오 로그인 추가 (#12)",              # 없는 타입
                        "feat: add kakao login (#12)",                   # 한글 요약 없음
                        "feat(Auth): 로그인 추가 (#12)"):                 # 범위 대문자
            result = self.commit(message)
            self.assertEqual(result.returncode, 1, message)
            self.assertIn("형식", result.stderr)

    def test_harness_commit_title_needs_no_issue_number(self):
        self.git("remote", "add", "origin", HARNESS)
        self.assertEqual(self.commit("feat(ui-design, ui-review): 기준을 추가한다").returncode, 0)
        self.assertEqual(self.commit("update readme").returncode, 1)

    def test_unlisted_repository_and_no_remote_are_not_checked(self):
        self.assertEqual(self.commit("wip").returncode, 0)
        self.git("remote", "add", "origin", "https://github.com/someone/other.git")
        self.assertEqual(self.commit("wip").returncode, 0)

    def test_still_strips_ai_co_author(self):
        self.git("remote", "add", "origin", TOADZIP)
        self.assertEqual(self.commit("docs: 추가 (#1)\n\nCo-Authored-By: Claude <noreply@anthropic.com>").returncode, 0)
        self.assertNotIn("Claude", self.git("log", "-1", "--format=%B").stdout)

    def test_commit_msg_runs_local_hook_only_after_rules_pass(self):
        self.git("remote", "add", "origin", TOADZIP)
        local = self.repo / ".git/hooks/commit-msg"
        local.write_text('#!/bin/sh\ncat "$1" > "$(dirname "$0")/seen"\nexit 3\n')
        local.chmod(0o755)
        seen = self.repo / ".git/hooks/seen"
        self.assertEqual(self.commit("wip").returncode, 1)
        self.assertFalse(seen.exists())
        result = self.commit("docs: 추가 (#1)\n\nCo-Authored-By: Codex <x@example.com>")
        self.assertEqual(result.returncode, 1)  # git은 commit-msg가 0이 아니면 1로 끝낸다
        self.assertEqual(seen.read_text().strip(), "docs: 추가 (#1)")

    def test_pre_push_checks_remote_branch_name(self):
        good = f"refs/heads/x {SHA} refs/heads/feat/12-kakao-login {ZERO}\n"
        self.assertEqual(self.pre_push(TOADZIP, good).returncode, 0)
        for branch in ("claude/review-cadence-0fe8b0", "feat/kakao-login", "develop", "feat/12-Kakao"):
            result = self.pre_push(TOADZIP, f"refs/heads/x {SHA} refs/heads/{branch} {ZERO}\n")
            self.assertEqual(result.returncode, 1, branch)
            self.assertIn(branch, result.stderr)
        self.assertEqual(self.pre_push(HARNESS, f"refs/heads/x {SHA} refs/heads/feat/repo-rule-hooks {ZERO}\n").returncode, 0)
        self.assertEqual(self.pre_push(HARNESS, f"refs/heads/x {SHA} refs/heads/claude/x-1 {ZERO}\n").returncode, 1)
        # 하네스는 PR 없이 main에 합쳐 push한다.
        self.assertEqual(self.pre_push(HARNESS, f"refs/heads/main {SHA} refs/heads/main {ZERO}\n").returncode, 0)

    def test_pre_push_allows_deletes_tags_and_unlisted_remotes(self):
        self.assertEqual(self.pre_push(TOADZIP, f"(delete) {ZERO} refs/heads/claude/old {SHA}\n").returncode, 0)
        self.assertEqual(self.pre_push(TOADZIP, f"refs/tags/v1 {SHA} refs/tags/v1 {ZERO}\n").returncode, 0)
        self.assertEqual(self.pre_push("https://github.com/someone/other.git",
                                       f"refs/heads/x {SHA} refs/heads/anything {ZERO}\n").returncode, 0)

    def test_pre_push_passes_the_same_refs_to_the_local_hook(self):
        local = self.repo / ".git/hooks/pre-push"
        local.write_text('#!/bin/sh\ncat > "$(dirname "$0")/seen"\necho "$1 $2" >> "$(dirname "$0")/seen"\nexit 3\n')
        local.chmod(0o755)
        refs = f"refs/heads/x {SHA} refs/heads/feat/12-a {ZERO}\nrefs/heads/y {SHA} refs/heads/fix/3-b {ZERO}\n"
        result = self.pre_push(TOADZIP, refs)
        self.assertEqual(result.returncode, 3)
        self.assertEqual((self.repo / ".git/hooks/seen").read_text(), refs + f"origin {TOADZIP}\n")


if __name__ == "__main__":
    unittest.main()
