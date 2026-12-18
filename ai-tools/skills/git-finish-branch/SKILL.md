---
name: git-finish-branch
description: Use when implementation is complete, all tests pass, and you need to decide how to integrate the work - guides completion of development work by presenting structured options for merge, PR, or cleanup
---

# Finishing a Development Branch

## Overview

Guide completion of development work by presenting clear options and handling chosen workflow.

**Core principle:** Verify tests → Detect environment → Present options → Execute choice → Check cleanup authorization.

**Announce at start:** "I'm using the git-finish-branch skill to complete this work."

## The Process

### Step 1: Verify Tests

**Before presenting options, verify tests pass:**

Use the repository's test entry point. For Python tests, [select the interpreter](../shell-pitfalls/references/tool-selection.md)
with the project dependencies and run `"$PYTHON_BIN" -m pytest` or the
project's test task with that interpreter first on PATH.

**If tests fail:**

```text
Tests failing (<N> failures). Must fix before completing:

[Show failures]

Cannot proceed with merge/PR until tests pass.
```

Stop. Don't proceed to Step 2.

**If tests pass:** Continue to Step 2.

### Step 2: Detect Environment

**Determine workspace state before presenting options:**

```bash
GIT_DIR=$(cd "$(git rev-parse --git-dir)" 2>/dev/null && pwd -P)
GIT_COMMON=$(cd "$(git rev-parse --git-common-dir)" 2>/dev/null && pwd -P)
```

This determines which menu to show and how cleanup works:

| State | Menu | Cleanup |
|-------|------|---------|
| `GIT_DIR == GIT_COMMON` (normal repo) | Standard 4 options | No worktree to clean up |
| `GIT_DIR != GIT_COMMON`, named branch | Standard 4 options | Provenance-based (see Step 6) |
| `GIT_DIR != GIT_COMMON`, detached HEAD | Reduced 3 options (no merge) | No cleanup (externally managed) |

### Step 3: Determine Base Branch

```bash
# Try common base branches
git merge-base HEAD main 2>/dev/null || git merge-base HEAD master 2>/dev/null
```

Or ask: "This branch split from main - is that correct?"

### Steps 4 through 6

Read [integration choices and cleanup](references/integration.md) before
presenting options or taking action. Respect the user's existing choice.
Preserve worktrees for PRs and when keeping work as-is. Only after a verified
merge or confirmed discard and explicit removal selection, follow
[guarded cleanup](../git-worktrees/references/guarded-cleanup.md). Use the
[shared guard](../git-worktrees/scripts/worktree-guard.py) for every removal.

## Common Mistakes

### Skipping test verification

- **Problem:** Merge broken code, create failing PR
- **Fix:** Always verify tests before offering options

### Open-ended questions

- **Problem:** "What should I do next?" is ambiguous
- **Fix:** Present exactly 4 structured options (or 3 for detached HEAD)

### Cleaning up worktree for Option 2

- **Problem:** Remove worktree user needs for PR iteration
- **Fix:** Preserve PR worktrees

### Deleting branch before removing worktree

- **Problem:** `git branch -d` fails because worktree still references the branch
- **Fix:** Check authorization and branch identity again after removal

### Mistaking location for ownership

Match the recorded checkout before changing directories. Preserve worktrees
whose origin is uncertain. A `.claude/worktrees/` checkout placed by
`EnterWorktree(name=…)` belongs to the harness. Leave it in place and use
`ExitWorktree` with the keep action.

### No confirmation for discard

- **Problem:** Accidentally delete work
- **Fix:** Require typed "discard" confirmation

### Treating a git error as a workflow decision

- **Problem:** `bad object`, `ambiguous argument`, `pathspec did not match`, or a
  repo stuck mid-rebase blocks the finish step, and the response is to pick a
  different integration option rather than fix the cause
- **Fix:** Diagnose first with
  [git-troubleshooting](../git-troubleshooting/SKILL.md), then return here. Note
  that `<op> --abort` deletes files staged during the conflicted operation
  without warning — move them out before aborting a stuck finish.

## Red Flags

**Never:**

- Proceed with failing tests
- Merge without verifying tests on result
- Delete work without confirmation
- Force-push without explicit request
- Remove a merged worktree before verifying the merge
- Clean up worktrees you didn't create (provenance check)
- Force cleanup or prune other worktree registrations

**Always:**

- Verify tests before offering options
- Detect environment before presenting menu
- Present exactly 4 options (or 3 for detached HEAD)
- Get typed confirmation for Option 4
- Keep detached or externally managed worktrees
- Check cleanup from the main checkout root and preserve both branch and
  worktree on any refusal
