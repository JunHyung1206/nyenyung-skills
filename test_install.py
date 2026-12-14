import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest
from unittest.mock import patch

from claude import install_settings


REPO = Path(__file__).resolve().parent


def hook(command):
    return {"type": "command", "command": command}


def group(*commands):
    return {"matcher": "Bash", "hooks": [hook(command) for command in commands]}


class InstallTests(unittest.TestCase):
    def setUp(self):
        work = tempfile.TemporaryDirectory()
        self.addCleanup(work.cleanup)
        self.root = Path(work.name)
        self.checkout = self.root / "checkout"
        for file in (
            "install.sh", "link.sh", "AGENTS.md", "codex/rules/default.rules",
            "claude/CLAUDE.md", "claude/agents/code-reviewer.md", "claude/install_settings.py",
            "git-hooks/dispatch", "skills/task-framing/SKILL.md", "skills/domain-model/SKILL.md",
            "gemini/GEMINI.md", "gemini/skills/opus-worker/SKILL.md",
        ):
            target = self.checkout / file
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(REPO / file, target)
        self.claude_config = self.root / "claude"
        self.claude_config.mkdir()
        self.settings = self.claude_config / "settings.json"
        self.state = self.claude_config / ".agent-harness-hooks.json"
        self.template = self.checkout / "claude/settings.harness.json"
        self.git_config = self.root / "gitconfig"
        self.codex_link = self.root / "codex/AGENTS.md"
        self.environment = {
            **os.environ,
            "HOME": str(self.root),
            "CLAUDE_CONFIG_DIR": str(self.claude_config),
            "CODEX_HOME": str(self.root / "codex"),
            "GIT_CONFIG_GLOBAL": str(self.git_config),
        }

    def write(self, path, data):
        path.write_text(json.dumps(data), encoding="utf-8")

    def install(self, *, succeeds=True):
        result = subprocess.run(
            [self.checkout / "install.sh"], env=self.environment, capture_output=True, text=True,
        )
        self.assertEqual(result.returncode, 0 if succeeds else 1, result.stdout + result.stderr)
        return result

    def test_replaces_and_removes_only_previously_applied_hooks(self):
        self.write(self.template, {"hooks": {"PreToolUse": [group("harness-v1")]}, "autoCompactWindow": 300000})
        self.write(self.settings, {
            "theme": "dark", "hooks": {"PreToolUse": [group("harness-v1", "machine", "untracked-older")]},
        })
        self.settings.chmod(0o640)
        self.install()
        initial = self.settings.read_bytes()
        self.install()
        self.assertEqual(self.settings.read_bytes(), initial)
        self.assertTrue(self.codex_link.is_symlink())
        self.assertEqual(
            (self.root / ".gemini/GEMINI.md").read_text(), (self.checkout / "gemini/GEMINI.md").read_text(),
        )
        self.assertEqual(
            (self.root / ".gemini/skills/opus-worker").resolve(), (self.checkout / "gemini/skills/opus-worker").resolve(),
        )
        self.assertEqual(
            (self.root / ".gemini/config/skills/opus-worker").resolve(),
            (self.checkout / "gemini/skills/opus-worker").resolve(),
        )
        # 공용 스킬 가운데 Gemini 목록에 있는 것만 Gemini에 걸린다. 워커가 쓰는 스킬은 Claude에만 걸린다.
        for skills in (".gemini/skills", ".gemini/config/skills"):
            self.assertEqual(
                (self.root / skills / "task-framing").resolve(), (self.checkout / "skills/task-framing").resolve(),
            )
            self.assertFalse((self.root / skills / "domain-model").is_symlink())
        self.assertEqual(
            (self.claude_config / "skills/domain-model").resolve(), (self.checkout / "skills/domain-model").resolve(),
        )
        self.assertIn("hooksPath", self.git_config.read_text())

        self.write(self.template, {"hooks": {"PreToolUse": [group("harness-v2")]}, "autoCompactWindow": 300000})
        self.install()
        settings = json.loads(self.settings.read_text())
        self.assertEqual(settings, {
            "theme": "dark",
            "autoCompactWindow": 300000,
            "hooks": {"PreToolUse": [group("machine", "untracked-older"), group("harness-v2")]},
        })
        self.assertEqual(self.settings.stat().st_mode & 0o777, 0o640)
        self.write(self.template, {"autoCompactWindow": 300000})
        self.install()
        self.assertEqual(json.loads(self.settings.read_text())["hooks"], {
            "PreToolUse": [group("machine", "untracked-older")],
        })
        self.assertEqual(json.loads(self.state.read_text()), {})

    def test_concurrent_machine_write_survives_and_install_can_retry(self):
        self.write(self.template, {"hooks": {"PreToolUse": [group("harness-v1")]}})
        self.install()
        self.write(self.template, {"hooks": {"PreToolUse": [group("harness-v2")]}})
        write_json = install_settings.write_json

        def write_with_other_writer(path, data, *args, **kwargs):
            write_json(path, data, *args, **kwargs)
            if path == self.state:
                self.write(self.settings, {
                    "theme": "dark", "hooks": {"PreToolUse": [group("harness-v1", "machine")]},
                })

        with patch.object(install_settings, "TEMPLATE", self.template), patch.object(
            install_settings, "write_json", side_effect=write_with_other_writer
        ):
            with self.assertRaisesRegex(ValueError, "changed during installation"):
                install_settings.install(self.settings)
        self.assertEqual(json.loads(self.settings.read_text())["theme"], "dark")
        self.write(self.template, {"hooks": {"PreToolUse": [group("harness-v3")]}})
        self.install()
        self.assertEqual(json.loads(self.settings.read_text()), {
            "theme": "dark", "hooks": {"PreToolUse": [group("machine"), group("harness-v3")]},
        })
        self.assertEqual(json.loads(self.state.read_text()), {"PreToolUse": [group("harness-v3")]})

    def test_invalid_settings_or_template_cannot_change_links_or_config(self):
        self.write(self.template, {"hooks": {"PreToolUse": [group("harness")]}})
        for path in (self.settings, self.template):
            with self.subTest(path=path):
                previous = path.read_bytes() if path.exists() else None
                path.write_text("{invalid", encoding="utf-8")
                self.install(succeeds=False)
                self.assertEqual(path.read_text(), "{invalid")
                self.assertFalse(self.codex_link.is_symlink())
                self.assertFalse(self.git_config.exists())
                self.assertFalse(self.state.exists())
                if previous is None:
                    path.unlink()
                else:
                    path.write_bytes(previous)

    def test_migrates_only_legacy_settings_link(self):
        self.write(self.template, {"hooks": {"PreToolUse": [group("harness")]}})
        external = self.root / "external.json"
        self.write(external, {"theme": "dark"})
        self.settings.symlink_to(external)
        self.install(succeeds=False)
        self.assertTrue(self.settings.is_symlink())
        self.assertFalse(self.codex_link.is_symlink())

        self.settings.unlink()
        legacy = self.checkout / "claude/settings.json"
        self.write(legacy, {"theme": "dark"})
        self.settings.symlink_to(legacy)
        self.install()
        self.assertFalse(self.settings.is_symlink())
        self.assertEqual(json.loads(self.settings.read_text())["theme"], "dark")
        self.assertEqual(json.loads(legacy.read_text()), {"theme": "dark"})

    def test_recovers_missing_legacy_target(self):
        self.write(self.template, {"hooks": {"PreToolUse": [group("harness")]}})
        self.settings.symlink_to(self.checkout / "claude/settings.json")
        self.install()
        self.assertFalse(self.settings.is_symlink())
        self.assertEqual(json.loads(self.settings.read_text()), json.loads(self.template.read_text()))

    def test_removes_dangling_gemini_skill_links(self):
        self.write(self.template, {"hooks": {"PreToolUse": [group("harness")]}})
        extra = self.checkout / "gemini/skills/temp-skill"
        extra.mkdir(parents=True)
        (extra / "SKILL.md").write_text("---\nname: temp-skill\n---\n", encoding="utf-8")
        self.install()
        cli_link = self.root / ".gemini/skills/temp-skill"
        agy_link = self.root / ".gemini/config/skills/temp-skill"
        self.assertTrue(cli_link.is_symlink())
        self.assertTrue(agy_link.is_symlink())
        shutil.rmtree(extra)
        self.install()
        self.assertFalse(cli_link.exists() or cli_link.is_symlink())
        self.assertFalse(agy_link.exists() or agy_link.is_symlink())

    def test_removes_gemini_links_to_skills_left_out_of_the_gemini_list(self):
        self.write(self.template, {"hooks": {"PreToolUse": [group("harness")]}})
        outside = self.root / "elsewhere/domain-model"
        outside.mkdir(parents=True)
        stale, foreign = [], []
        for skills in (".gemini/skills", ".gemini/config/skills"):
            folder = self.root / skills
            folder.mkdir(parents=True)
            # 예전 설치가 건 링크: 대상 폴더가 저장소에 남아 있어 dangling 정리로는 지워지지 않는다.
            (folder / "domain-model").symlink_to(self.checkout / "skills/domain-model")
            stale.append(folder / "domain-model")
            # 저장소 밖을 가리키는 링크는 사용자가 따로 둔 것이라 건드리지 않는다.
            (folder / "my-skill").symlink_to(outside)
            foreign.append(folder / "my-skill")
        check = subprocess.run(
            [self.checkout / "link.sh", "--check"], env=self.environment, capture_output=True, text=True,
        )
        self.assertEqual(check.returncode, 1)
        for link in stale:
            self.assertIn(f"not for gemini: {link}", check.stdout)
            self.assertTrue(link.is_symlink())
        self.install()
        for link in stale:
            self.assertFalse(link.is_symlink())
        for link in foreign:
            self.assertTrue(link.is_symlink())
        self.assertTrue((self.root / ".gemini/skills/task-framing").is_symlink())
        self.assertTrue((self.claude_config / "skills/domain-model").is_symlink())
        # 설치 뒤에는 걸 것도 지울 것도 남지 않는다.
        settled = subprocess.run(
            [self.checkout / "link.sh", "--check"], env=self.environment, capture_output=True, text=True,
        )
        self.assertEqual((settled.returncode, settled.stdout), (0, ""))


if __name__ == "__main__":
    unittest.main()
