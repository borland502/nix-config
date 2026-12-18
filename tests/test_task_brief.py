"""Exercise the deployed handoff scripts with a disposable repository and cache."""

import os
import subprocess
import tempfile
import unittest
from pathlib import Path

SCRIPTS = (
    Path(__file__).resolve().parents[1]
    / "ai-tools/skills/flow-subagent-driven-development/scripts"
)
HEADER = """# Example plan

> **For agentic workers:** Use the execution workflow.

**Goal:** Preserve the catalog.

## Global Constraints

Keep every identifier verbatim.

````markdown
```
### Task 2: Example inside a fence
```
````

"""
FIRST = """### Task 1: Import

#### Step 1

- [ ] Read the catalog.

"""
LAST = """### Task 10. Export

#### Step 1

  ~~~markdown
### Task 2: Fenced example
## Closing checks
  ~~~~

- [ ] Export the catalog.

"""
CLOSING = """## Controller verification

- [ ] Run all checks.
"""


class TaskBriefTests(unittest.TestCase):
    def setUp(self):
        sandbox = tempfile.TemporaryDirectory()
        self.addCleanup(sandbox.cleanup)
        self.root = Path(sandbox.name).resolve()
        self.repo = self.root / "project"
        self.cache = self.root / "cache"
        self.env = {
            **os.environ,
            "HOME": str(self.root),
            "XDG_CACHE_HOME": str(self.cache),
            "GIT_CONFIG_NOSYSTEM": "1",
        }
        subprocess.run(["git", "init", "-q", self.repo], env=self.env, check=True)
        self.plan = self.root / "example plan.md"
        self.plan.write_text(HEADER + FIRST + LAST + CLOSING)
        self.out = self.root / "my brief.md"

    def brief(self, number, *output):
        return subprocess.run(
            [SCRIPTS / "task-brief", self.plan, number, *output],
            cwd=self.repo,
            check=False,
            env=self.env,
            text=True,
            capture_output=True,
        )

    def test_default_output_keeps_shared_requirements_and_only_requested_task(self):
        result = self.brief("1")
        self.assertEqual(result.returncode, 0, result.stderr)
        (brief,) = (self.cache / "copilot").glob("sdd-*/task-1-brief.md")
        self.assertIn(str(brief), result.stdout)
        self.assertFalse((self.repo / ".superpowers").exists())
        text = brief.read_text()
        self.assertIn("**Goal:** Preserve the catalog.", text)
        self.assertIn("## Global Constraints\n\nKeep every identifier verbatim.", text)
        self.assertNotIn("For agentic workers", text)
        self.assertTrue(text.endswith(FIRST), text)
        self.assertNotIn("Export", text)

    def test_last_task_retains_nested_steps_and_fences(self):
        header = HEADER.replace(
            "> **For agentic workers:** Use", "> For agentic workers use\n> only"
        )
        self.plan.write_text(header + FIRST + LAST + CLOSING)
        result = self.brief("10", self.out)
        self.assertEqual(result.returncode, 0, result.stderr)
        text = self.out.read_text()
        self.assertTrue(text.endswith(LAST), text)
        self.assertIn("Keep every identifier verbatim.", text)
        self.assertNotIn("Import", text)
        self.assertNotIn("For agentic workers", text)
        self.assertNotIn("execution workflow", text)

    def test_closing_section_at_same_or_shallower_level_is_controller_only(self):
        for level in ("##", "###"):
            with self.subTest(level=level):
                self.plan.write_text(HEADER + FIRST + CLOSING.replace("##", level))
                result = self.brief("1", self.out)
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertNotIn("Controller verification", self.out.read_text())

    def test_missing_or_fenced_task_leaves_no_partial_or_overwritten_output(self):
        result = self.brief("3", self.out)
        self.assertEqual(result.returncode, 3)
        self.assertFalse(self.out.exists())
        self.out.write_text("previous")
        result = self.brief("2", self.out)
        self.assertEqual(result.returncode, 3)
        self.assertIn("not found", result.stderr)
        self.assertEqual(self.out.read_text(), "previous")

    def test_missing_task_preserves_cached_brief(self):
        self.assertEqual(self.brief("1").returncode, 0)
        (brief,) = (self.cache / "copilot").glob("sdd-*/task-1-brief.md")
        old = brief.read_text()
        self.plan.write_text(HEADER + LAST + CLOSING)
        self.assertEqual(self.brief("1").returncode, 3)
        self.assertEqual(brief.read_text(), old)

    def test_rejects_invalid_number_and_unsafe_destinations(self):
        self.out.symlink_to(self.plan)
        for number, dest in (
            (".*", self.root / "x"),
            ("1", self.out),
            ("1", self.plan),
        ):
            with self.subTest(number=number, dest=dest):
                self.plan.write_text(HEADER + FIRST + LAST + CLOSING)
                result = self.brief(number, dest)
                self.assertEqual(result.returncode, 2)
                self.assertEqual(self.plan.read_text(), HEADER + FIRST + LAST + CLOSING)

    def test_unclosed_fence_cannot_expose_other_tasks(self):
        self.plan.write_text(FIRST + "```example\n" + LAST + CLOSING)
        result = self.brief("1", self.out)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("fence", result.stderr)
        self.assertFalse(self.out.exists())
