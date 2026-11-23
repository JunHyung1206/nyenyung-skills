import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

HOOK = Path(__file__).with_name("check_pr_rules.py")
TOADZIP = "https://github.com/woowacourse-teams/2026-toadzip.git"
GOOD_TITLE = "'feat(auth): 카카오 로그인 콜백 추가 (#12)'"


class CheckPrRulesTests(unittest.TestCase):
    def setUp(self):
        work = tempfile.TemporaryDirectory()
        self.addCleanup(work.cleanup)
        self.root = Path(work.name)
        self.toadzip = self.root / "toadzip"
        self.other = self.root / "other"
        self.harness = self.root / "harness"
        for repo, url in ((self.toadzip, TOADZIP), (self.other, "https://github.com/someone/other.git"),
                          (self.harness, "https://github.com/JunHyung1206/nyenyung-skills.git")):
            repo.mkdir()
            subprocess.run(["git", "init", "-q"], cwd=repo, check=True)
            subprocess.run(["git", "remote", "add", "origin", url], cwd=repo, check=True)

    def run_hook(self, command, cwd=None):
        event = json.dumps({"tool_name": "Bash", "tool_input": {"command": command}, "cwd": str(cwd or self.toadzip)})
        return subprocess.run([sys.executable, str(HOOK)], input=event, text=True, capture_output=True)

    def test_create_needs_rule_base_and_title(self):
        self.assertEqual(self.run_hook(f"gh pr create --base develop --title {GOOD_TITLE} --body x").returncode, 0)
        self.assertEqual(self.run_hook(f"gh pr create -B develop -t {GOOD_TITLE}").returncode, 0)
        self.assertEqual(self.run_hook("gh pr create --base=develop --fill").returncode, 0)
        self.assertEqual(self.run_hook(f"gh pr create -Bdevelop -t{GOOD_TITLE}").returncode, 0)
        for command, reason in ((f"gh pr create --title {GOOD_TITLE}", "PR 대상 브랜치"),  # base 없음 → 기본 브랜치로 열림
                                (f"gh pr create --base main --title {GOOD_TITLE}", "PR 대상 브랜치"),
                                (f"env GH_PROMPT_DISABLED=1 gh pr create --base main --title {GOOD_TITLE}", "PR 대상 브랜치"),
                                (f"if gh pr create -B main -t {GOOD_TITLE}; then echo ok; fi", "PR 대상 브랜치"),
                                ("gh pr create --base develop --title '카카오 로그인'", "제목 형식"),
                                ("gh pr create -Bdevelop -t'카카오 로그인'", "제목 형식")):
            result = self.run_hook(command)
            self.assertEqual(result.returncode, 2, command)
            self.assertIn(reason, result.stderr, command)

    def test_toadzip_release_pr_goes_from_develop_to_main(self):
        # CONTRIBUTING: 운영 배포는 develop → main PR. 제목은 '#이슈' 없이 써 왔다.
        release = "gh pr create --base main --head develop --title 'chore(release): develop 변경사항 운영 반영'"
        self.assertEqual(self.run_hook(release).returncode, 0)
        self.assertEqual(self.run_hook(f"gh pr create --base main --head feat/12-a --title {GOOD_TITLE}").returncode, 2)
        result = self.run_hook("gh pr create --base main --title 'chore(release): 운영 반영'")  # head를 안 적음
        self.assertEqual(result.returncode, 2)
        self.assertIn("--head develop", result.stderr)

    def test_harness_pr_targets_main_without_issue_number(self):
        ok = "gh pr create --base main --title 'feat(hooks): 저장소 규칙 훅 추가'"
        self.assertEqual(self.run_hook(ok, cwd=self.harness).returncode, 0)
        result = self.run_hook("gh pr create --base develop --title 'feat(hooks): 저장소 규칙 훅 추가'", cwd=self.harness)
        self.assertEqual(result.returncode, 2)
        self.assertIn("PR 대상 브랜치는 main", result.stderr)

    def test_edit_checks_only_given_fields(self):
        self.assertEqual(self.run_hook("gh pr edit 12 --add-label bug").returncode, 0)
        self.assertEqual(self.run_hook("gh pr edit 12 --base main").returncode, 2)
        self.assertEqual(self.run_hook("gh pr edit 12 --title 'wip'").returncode, 2)

    def test_repository_comes_from_repo_flag_or_cd(self):
        self.assertEqual(self.run_hook("gh pr create --title wip", cwd=self.other).returncode, 0)
        self.assertEqual(self.run_hook(f"cd {self.toadzip} && gh pr create --title wip", cwd=self.other).returncode, 2)
        # 서브셸 안의 cd는 밖으로 이어지지 않는다.
        self.assertEqual(self.run_hook(f"(cd {self.toadzip} && ls); gh pr create --title wip", cwd=self.other).returncode, 0)
        self.assertEqual(self.run_hook("gh pr create -R woowacourse-teams/2026-toadzip --title wip",
                                       cwd=self.other).returncode, 2)

    def test_title_built_at_run_time_is_not_judged(self):
        self.assertEqual(self.run_hook('gh pr create --base develop --title "$(git log -1 --format=%s)"').returncode, 0)

    def test_blocks_no_verify_only_in_rule_repositories(self):
        for command in ("git commit --no-verify -m x", "git commit -anm x", "git push --no-verify origin HEAD",
                        f"git -C {self.toadzip} commit -n -m x", "/usr/bin/git commit --no-verify -m x"):
            self.assertEqual(self.run_hook(command, cwd=self.other if "-C" in command else None).returncode, 2, command)
        self.assertEqual(self.run_hook("git push -n origin HEAD").returncode, 0)  # push -n은 --dry-run
        for command in ("git commit -am 'docs: 추가 (#1)'", "git commit -uno -m x", "git commit -mnote"):
            self.assertEqual(self.run_hook(command).returncode, 0, command)  # -u·-m 뒤 글자는 옵션 값
        self.assertEqual(self.run_hook("git commit --no-verify -m x", cwd=self.other).returncode, 0)

    def test_ignores_unrelated_commands_and_bad_input(self):
        self.assertEqual(self.run_hook("echo 'gh pr create --base main'").returncode, 0)
        result = subprocess.run([sys.executable, str(HOOK)], input="not json", text=True, capture_output=True)
        self.assertEqual(result.returncode, 0)


if __name__ == "__main__":
    unittest.main()
