# Guarded cleanup

Keep the worktree by default. A merge, a discard choice, a path prefix or
session binding alone grants no authority to remove it. Preserve detached,
externally managed, custom-location and unknown worktrees. Never run a
repository-wide prune or force removal.

Before changing directories, match the original creation record to the
current checkout. Record its absolute physical path, branch and the **current
full commit ID** reviewed for merge or discard. A later commit needs review
again. Use `git worktree list --porcelain -z` when parsing registrations.
Never derive the target from the main checkout after switching to it.

Run the [shared guard](../scripts/worktree-guard.py) from the verified main
checkout root in its project environment. Set `GUARD` to the absolute path
of that trusted skill script and use the [project interpreter](../../shell-pitfalls/references/tool-selection.md).
First check without removing anything.

```bash
"$PYTHON_BIN" "$GUARD" cleanup "$BRANCH_NAME" "$WORKTREE_PATH" --head "$REVIEWED_HEAD"
```

The guard requires an exact, unlocked registration at the branch path under
an ignored root `.worktrees/` or `worktrees/`, or under the exact repository
and root-hash cache directory from [creation](creation-and-binding.md).
It rejects redirects, repository, branch or commit mismatches, and any
staged, unstaged, untracked or ignored files. If checks fail, preserve the
worktree and branch. Report the cause without exposing file contents.

Only when the user explicitly authorized removal of **this checkout**, repeat
the same command with one of the following endings. It rechecks before removal.

- After a successful merge and passing tests, append
  `--remove-after merge --base "$BASE_BRANCH"`. The main checkout must still
  be on that branch and include the reviewed commit.
- After the user confirmed the exact discard with `discard`, append
  `--remove-after discard`. This leaves unmerged commits on the branch.

The guard removes only that worktree and keeps its branch. Handle separately
authorized branch deletion according to [integration choices](../../git-finish-branch/references/integration.md).
