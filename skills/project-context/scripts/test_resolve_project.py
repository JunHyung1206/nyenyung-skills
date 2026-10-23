import os
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

from resolve_project import resolve_project


class ResolveProjectTest(unittest.TestCase):
    def setUp(self):
        self.sandbox = tempfile.TemporaryDirectory(prefix="project-context-test-")
        self.addCleanup(self.sandbox.cleanup)
        self.base = Path(self.sandbox.name).resolve()
        self.environment = patch.dict(os.environ, {
            "GIT_CONFIG_NOSYSTEM": "1",
            "GIT_CONFIG_GLOBAL": os.devnull,
            "GIT_CEILING_DIRECTORIES": str(self.base.parent),
        })
        self.environment.start()
        self.addCleanup(self.environment.stop)
        self.repo = self.new_repo(self.base / "repo")
        self.context = self.base / "external-context"

    def git(self, *args):
        return subprocess.run(["git", *map(str, args)], check=True, capture_output=True, text=True)

    def new_repo(self, path):
        self.git("-c", "init.defaultBranch=main", "init", "--quiet", path)
        return path

    def test_lookup_is_read_only_and_subdirectories_share_identity(self):
        nested = self.repo / "backend"
        nested.mkdir()
        first = resolve_project(self.repo, self.context)
        second = resolve_project(nested, self.context)
        self.assertEqual(first, second)
        self.assertFalse(self.context.exists())

    def test_linked_worktree_shares_records(self):
        self.git("-C", self.repo, "-c", "user.name=Context Test", "-c", "user.email=context@example.invalid",
                 "-c", "commit.gpgsign=false", "commit", "--quiet", "--allow-empty", "-m", "fixture")
        linked = self.base / "linked"
        self.git("-C", self.repo, "worktree", "add", "--quiet", "--detach", linked)
        first = resolve_project(self.repo, self.context)
        second = resolve_project(linked, self.context)
        self.assertEqual(first["memory_dir"], second["memory_dir"])
        self.assertEqual(first["project_id"], second["project_id"])
        self.assertNotEqual(first["repo_root"], second["repo_root"])

    def test_same_named_repositories_do_not_share_records(self):
        other = self.new_repo(self.base / "other" / "repo")
        self.assertNotEqual(resolve_project(self.repo, self.context)["memory_dir"],
                            resolve_project(other, self.context)["memory_dir"])

    def test_rejects_context_inside_checkout(self):
        with self.assertRaises(ValueError):
            resolve_project(self.repo, self.repo / "docs" / "context")

    def test_rejects_symlink_back_into_checkout(self):
        shortcut = self.base / "shortcut"
        shortcut.symlink_to(self.repo, target_is_directory=True)
        with self.assertRaises(ValueError):
            resolve_project(self.repo, shortcut / "context")

    def test_rejects_context_inside_other_repository(self):
        other = self.new_repo(self.base / "other")
        with self.assertRaises(ValueError):
            resolve_project(self.repo, other / "records")

    def test_rejects_project_directory_symlink_into_checkout(self):
        output = resolve_project(self.repo, self.context)
        destination = Path(output["memory_dir"])
        destination.parent.mkdir(parents=True)
        destination.symlink_to(self.repo, target_is_directory=True)
        with self.assertRaises(ValueError):
            resolve_project(self.repo, self.context)

    def test_rejects_non_repository_and_file_parent(self):
        with self.assertRaises(ValueError):
            resolve_project(self.base, self.context)
        self.context.write_text("a file, not a directory")
        with self.assertRaises(ValueError):
            resolve_project(self.repo, self.context)

    def test_default_location_respects_codex_home_and_external_boundary(self):
        with patch.dict(os.environ, {"CODEX_HOME": str(self.base / "codex")}):
            self.assertEqual(str(self.base / "codex" / "project-context"),
                             resolve_project(self.repo)["context_root"])
        with patch.dict(os.environ, {"CODEX_HOME": str(self.repo / ".codex")}):
            with self.assertRaises(ValueError):
                resolve_project(self.repo)


if __name__ == "__main__":
    unittest.main()
