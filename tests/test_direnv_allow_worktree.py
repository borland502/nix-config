"""direnv-allow-worktree: approve a linked worktree's .envrc only when it matches."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
HELPER = ROOT / "chezmoi/dot_local/bin/executable_direnv-allow-worktree"
HOOK_FILES = (
    ".githooks/post-checkout",
    "chezmoi/dot_config/git/hooks/executable_post-checkout",
    "chezmoi/dot_local/bin/executable_direnv-allow-worktree",
)
ENVRC = "export FIXTURE=1\n"


@unittest.skipUnless(shutil.which("direnv") and shutil.which("jq"), "needs direnv and jq")
class DirenvAllowWorktreeTests(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp()).resolve()
        self.addCleanup(shutil.rmtree, self.tmp)
        self.env = {k: v for k, v in os.environ.items()
                    if not k.startswith(("DIRENV_", "GIT_"))}
        self.env.update(
            HOME=str(self.tmp / "home"),
            XDG_CONFIG_HOME=str(self.tmp / "config"),
            XDG_DATA_HOME=str(self.tmp / "data"),
            GIT_CONFIG_NOSYSTEM="1",
            GIT_AUTHOR_NAME="t", GIT_AUTHOR_EMAIL="t@example.invalid",
            GIT_COMMITTER_NAME="t", GIT_COMMITTER_EMAIL="t@example.invalid",
        )
        # Keep a deployed copy off PATH so tests exercise this checkout's helper.
        self.env["PATH"] = os.pathsep.join(
            p for p in self.env["PATH"].split(os.pathsep)
            if not (Path(p) / "direnv-allow-worktree").exists())
        (self.tmp / "home").mkdir()
        seed = self.tmp / "seed"
        self.git("init", "-q", "-b", "main", str(seed))
        (seed / ".envrc").write_text(ENVRC)
        for name in HOOK_FILES:
            target = seed / name
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(ROOT / name, target)
        self.git("-C", str(seed), "add", "-A")
        self.git("-C", str(seed), "commit", "-qm", "seed")
        self.git("clone", "-q", "--bare", str(seed), str(self.tmp / "origin.git"))
        self.main = self.tmp / "main"
        self.git("clone", "-q", str(self.tmp / "origin.git"), str(self.main))

    def git(self, *args, check=True):
        return subprocess.run(["git", *args], env=self.env, check=check,
                              capture_output=True, text=True)

    def direnv(self, *args, cwd=None):
        return subprocess.run(["direnv", *args], env=self.env, cwd=cwd,
                              check=True, capture_output=True, text=True)

    def allowed(self, checkout):
        status = json.loads(self.direnv("status", "--json", cwd=checkout).stdout)
        return status["state"]["foundRC"]["allowed"] == 0

    def worktree(self, name, hooks=False):
        path = self.tmp / name
        hooks_path = ["-c", "core.hooksPath=.githooks"] if hooks else ["-c", f"core.hooksPath={self.tmp / 'no-hooks'}"]
        result = self.git(*hooks_path, "-C", str(self.main), "worktree", "add", "-q", "-b", name, str(path), "origin/main")
        return path, result

    def helper(self, *args, cwd=None):
        return subprocess.run([str(HELPER), *args], env=self.env, cwd=cwd,
                              capture_output=True, text=True)

    def test_approves_worktree_matching_approved_main_and_default_branch(self):
        self.direnv("allow", str(self.main / ".envrc"))
        wt, _ = self.worktree("wt")
        self.assertFalse(self.allowed(wt))
        result = self.helper(str(wt))
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("approved", result.stdout + result.stderr)
        self.assertTrue(self.allowed(wt))

    def test_refusals_leave_worktree_blocked(self):
        cases = {
            "differs from": lambda wt: (wt / ".envrc").write_text(ENVRC + "export MORE=1\n"),
            "is not approved": lambda wt: self.direnv("deny", str(self.main / ".envrc")),
            "differs from the copy on origin/main": lambda wt: [
                (path / ".envrc").write_text(ENVRC + "export LOCAL=1\n") for path in (self.main, wt)
            ] and self.direnv("allow", str(self.main / ".envrc")),
            "not a regular file": lambda wt: ((wt / ".envrc").unlink(), (wt / ".envrc").symlink_to(self.main / ".envrc")),
            # An explicit `direnv deny` of the worktree is the user's decision.
            "was denied": lambda wt: self.direnv("deny", str(wt / ".envrc")),
        }
        for number, (reason, arrange) in enumerate(cases.items()):
            with self.subTest(reason):
                (self.main / ".envrc").write_text(ENVRC)
                self.direnv("allow", str(self.main / ".envrc"))
                wt, _ = self.worktree(f"refuse{number}")
                arrange(wt)
                result = self.helper(str(wt))
                self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
                self.assertIn(reason, result.stderr)
                self.assertFalse(self.allowed(wt))

    def test_main_checkout_and_missing_envrc_are_left_alone(self):
        self.direnv("allow", str(self.main / ".envrc"))
        result = self.helper(str(self.main))
        self.assertEqual(result.returncode, 0, result.stderr)
        wt, _ = self.worktree("bare")
        (wt / ".envrc").unlink()
        result = self.helper(str(wt))
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_all_approves_each_matching_worktree_and_reports_the_rest(self):
        self.direnv("allow", str(self.main / ".envrc"))
        good, _ = self.worktree("good")
        changed, _ = self.worktree("changed")
        (changed / ".envrc").write_text(ENVRC + "export CHANGED=1\n")
        result = self.helper("--all", str(self.main))
        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        self.assertTrue(self.allowed(good))
        self.assertFalse(self.allowed(changed))
        self.assertIn(str(changed), result.stderr)

    def test_worktree_add_hook_approves_and_never_fails_checkout(self):
        wt, result = self.worktree("unapproved-main", hooks=True)
        self.assertEqual(result.returncode, 0)
        self.assertFalse(self.allowed(wt))
        self.direnv("allow", str(self.main / ".envrc"))
        wt, result = self.worktree("hooked", hooks=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertTrue(self.allowed(wt), result.stderr)


if __name__ == "__main__":
    unittest.main()
