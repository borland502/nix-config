"""Exercise both worktree workflows in real, disposable repositories."""

import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

GUARD = (
    Path(__file__).resolve().parents[1]
    / "ai-tools/skills/git-worktrees/scripts/worktree-guard.py"
)


class WorktreeGuardTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(prefix="worktree guard ")
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.main = self.root / "main repo"
        self.cache = self.root / "cache dir"
        self.env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
        self.env.update(
            HOME=str(self.root),
            XDG_CONFIG_HOME=str(self.root / "config"),
            XDG_CACHE_HOME=str(self.cache),
            GIT_CONFIG_GLOBAL=os.devnull,
            GIT_CONFIG_NOSYSTEM="1",
            GIT_AUTHOR_NAME="Fixture",
            GIT_AUTHOR_EMAIL="fixture@example.invalid",
            GIT_COMMITTER_NAME="Fixture",
            GIT_COMMITTER_EMAIL="fixture@example.invalid",
        )
        self.git(self.root, "init", "-q", "-b", "main", self.main)
        (self.main / ".gitignore").write_text(".worktrees/\nworktrees/\nignored/\n")
        (self.main / "tracked").write_text("original\n")
        self.git(self.main, "add", ".")
        self.git(self.main, "commit", "-qm", "initial")
        self.head = self.git(self.main, "rev-parse", "HEAD")
        self.branch = "topic/nested"
        self.tree = self.main / ".worktrees" / self.branch

    def git(self, cwd, *args, **kwargs):
        return subprocess.run(
            ["git", *args],
            cwd=cwd,
            env=self.env,
            capture_output=True,
            text=True,
            check=True,
            **kwargs,
        ).stdout.strip()

    def guard(self, *args, success=True, cwd=None):
        result = subprocess.run(
            [sys.executable, GUARD, *args],
            cwd=cwd or self.main,
            env=self.env,
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(result.returncode == 0, success, result.stdout + result.stderr)
        self.assertNotIn("Traceback", result.stderr)
        return result

    def add(self, path=None, branch=None, repo=None):
        self.git(
            repo or self.main,
            "worktree",
            "add",
            "-qb",
            branch or self.branch,
            path or self.tree,
        )

    def cleanup(self, *args, success=True, cwd=None):
        return self.guard(
            "cleanup",
            self.branch,
            self.tree,
            "--head",
            self.head,
            *args,
            success=success,
            cwd=cwd,
        )

    def refuse(self, *args):
        self.cleanup(*(args or ("--remove-after", "discard")), success=False)
        self.assertTrue((self.tree / ".git").is_file())

    def test_preview_preserves_then_explicit_merge_removes_only_the_target(self):
        self.add()
        sibling = self.tree.with_name("sibling")
        self.add(sibling, "topic/sibling")
        # A stale registration must survive targeted removal too.
        missing = self.root / "missing"
        self.add(missing, "missing")
        missing.rename(self.root / "moved")
        self.cleanup()
        self.assertTrue(self.tree.exists())
        self.refuse("--remove-after", "merge")
        self.refuse("--remove-after", "push")
        self.cleanup("--remove-after", "merge", "--base", "main")
        self.assertFalse(self.tree.exists())
        self.assertTrue(sibling.exists())
        self.assertIn(
            str(missing), self.git(self.main, "worktree", "list", "--porcelain")
        )
        self.assertEqual(self.git(self.main, "rev-parse", self.branch), self.head)

    def test_declines_changed_tracked_staged_untracked_and_ignored_files(self):
        self.add()
        for kind in ("tracked", "staged", "untracked", "ignored/note"):
            with self.subTest(kind):
                item = self.tree / kind
                item.parent.mkdir(exist_ok=True)
                item.write_text("local changes")
                if kind == "staged":
                    self.git(self.tree, "add", kind)
                self.refuse()
                self.assertEqual(item.read_text(), "local changes")
                if kind == "tracked":
                    self.git(self.tree, "restore", kind)
                else:
                    if kind == "staged":
                        self.git(self.tree, "restore", "--staged", kind)
                    item.unlink()

    def test_declines_wrong_branch_detached_head_and_changed_commit(self):
        self.add()
        self.git(self.tree, "switch", "-qc", "other")
        self.refuse()
        self.git(self.tree, "switch", "--detach", "-q")
        self.refuse()
        self.git(self.tree, "switch", "-q", self.branch)
        self.git(self.tree, "commit", "--allow-empty", "-qm", "new")
        self.refuse()
        self.head = self.git(self.tree, "rev-parse", "HEAD")
        self.refuse("--remove-after", "merge", "--base", "main")
        self.cleanup("--remove-after", "discard")
        self.assertFalse(self.tree.exists())
        self.assertEqual(self.git(self.main, "rev-parse", self.branch), self.head)

    def test_declines_other_repository_and_nonmain_invocation(self):
        other = self.root / "other"
        self.git(self.root, "clone", "-q", self.main, other)
        self.add(repo=other)
        self.refuse()
        self.cleanup("--remove-after", "discard", cwd=self.tree, success=False)
        self.assertTrue(self.tree.exists())

    def test_declines_nonignored_local_path_and_hidden_index_changes(self):
        self.add()
        (self.main / ".gitignore").write_text("")
        self.refuse()
        self.git(self.main, "restore", ".gitignore")
        self.git(self.tree, "update-index", "--assume-unchanged", "tracked")
        (self.tree / "tracked").write_text("changed locally")
        self.refuse()

    def test_declines_aliased_checkout_and_existing_destination(self):
        self.add()
        self.guard("create", self.branch, success=False)
        alias = self.root / "alias"
        alias.symlink_to(self.tree)
        self.tree = alias
        self.refuse()

    def test_declines_nonignored_preference_and_preserves_external_preference(self):
        self.guard("create", self.branch, "--location", "visible", success=False)
        self.assertFalse((self.main / "visible").exists())
        preferred = self.root / "my trees"
        self.tree = preferred / self.branch
        self.guard("create", self.branch, "--location", preferred)
        self.refuse()

    def test_declines_cache_fallback_inside_unignored_repository(self):
        (self.main / ".gitignore").write_text("")
        self.env["XDG_CACHE_HOME"] = str(self.main / "local cache")
        self.guard("create", self.branch, success=False)
        self.assertFalse((self.main / "local cache").exists())

    def test_preview_rejects_unreadable_directories(self):
        self.add()
        blocked = self.tree / "blocked"
        blocked.mkdir()
        (blocked / "untracked").write_text("local data")
        blocked.chmod(0)
        try:
            if os.access(blocked, os.R_OK):
                self.skipTest("this account can read a mode 000 directory")
            self.cleanup(success=False)
        finally:
            blocked.chmod(0o700)

    def test_locked_worktree_is_preserved(self):
        self.add()
        self.git(self.main, "worktree", "lock", self.tree)
        self.cleanup(success=False)
        self.refuse()

    def test_declines_substituted_checkout_with_copied_metadata(self):
        original = self.root / "other checkout"
        self.add(original)
        self.tree.mkdir(parents=True)
        for name in (".git", ".gitignore", "tracked"):
            (self.tree / name).write_bytes((original / name).read_bytes())
        self.refuse()
        self.assertTrue(original.exists())

    def test_declines_unmanaged_or_wrongly_named_locations(self):
        for prefix in (
            self.main / ".claude/worktrees",
            self.main / ".worktrees/extra",
            self.cache / "git-worktrees/main-repo-wrong",
        ):
            with self.subTest(prefix):
                self.branch = f"feature-{prefix.name}"
                self.tree = prefix / self.branch
                self.add()
                self.refuse()

    def test_declines_redirected_parent_before_creation_and_cleanup(self):
        real = self.root / "elsewhere"
        real.mkdir()
        self.tree.parent.parent.mkdir()
        self.tree.parent.symlink_to(real)
        self.guard("create", self.branch, success=False)
        self.assertFalse((real / "nested").exists())
        self.add(real / "nested")
        self.refuse()
        self.assertTrue((real / "nested").exists())

    def test_creation_checks_local_commits_before_adding(self):
        self.git(self.main, "commit", "--allow-empty", "-qm", "needed")
        needed = self.git(self.main, "rev-parse", "HEAD")
        self.guard(
            "create",
            self.branch,
            "--base",
            self.head,
            "--expect",
            needed,
            success=False,
        )
        self.assertFalse(self.tree.exists())
        self.guard("create", self.branch, "--expect", self.head, "--expect", needed)
        self.assertEqual(self.git(self.tree, "rev-parse", "HEAD"), needed)
        self.assertEqual(self.git(self.tree, "branch", "--show-current"), self.branch)

    def test_cache_and_legacy_worktrees_round_trip(self):
        (self.main / ".gitignore").write_text("worktrees/\n")
        (self.main / "worktrees").mkdir()
        self.tree = self.main / "worktrees" / self.branch
        self.guard("create", self.branch)
        self.cleanup("--remove-after", "discard")
        self.assertFalse(self.tree.exists())

        self.branch = "topic/second"
        (self.main / ".gitignore").write_text("")
        digest = self.git(self.main, "hash-object", "--stdin", input=str(self.main))
        self.tree = self.cache / f"git-worktrees/main-repo-{digest}" / self.branch
        self.guard("create", self.branch)
        self.cleanup("--remove-after", "discard")
        self.assertFalse(self.tree.exists())


if __name__ == "__main__":
    unittest.main()
