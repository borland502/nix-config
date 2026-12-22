# Integration choices and cleanup

## Step 4: Present Options

**Normal repo and named-branch worktree — present exactly these 4 options:**

```text
Implementation complete. What would you like to do?

1. Merge back to <base-branch> locally
2. Push and create a Pull Request
3. Keep the branch as-is (I'll handle it later)
4. Discard this work

Which option?
```

**Detached HEAD — present exactly these 3 options:**

```text
Implementation complete. You're on a detached HEAD (externally managed workspace).

1. Push as new branch and create a Pull Request
2. Keep as-is (I'll handle it later)
3. Discard this work

Which option?
```

**Don't add explanation** - keep options concise.

## Step 5: Execute Choice

Before switching directories, identify the checked-out branch, its tested
full commit ID, the absolute worktree root and the main checkout. Match them
to the worktree creation record. Use the original worktree path for Step 6.
For detached HEAD, retain the workspace and create a named branch before a
requested push. Never delete a detached workspace.

### Option 1: Merge Locally

Merge only on explicit instruction. From the verified main checkout, ensure
no unrelated changes are at risk, check out the requested base and update it
as authorized. Verify the feature branch still points to the tested commit
before merging. Stop on any failure.

```bash
git checkout "$BASE_BRANCH"
git pull
git merge "$REVIEWED_HEAD"
```

Run the project tests again on the merged result. Proceed to Step 6 only
after they pass.

### Option 2: Push and Create PR

```bash
# Push branch
git push -u origin <feature-branch>
```

Use absolute URLs for every link in the PR description. GitHub resolves a
relative path such as `docs/guide.md` against the PR's URL, so it returns 404.
Link a file by commit so the link outlives the branch:

```markdown
[guide](https://github.com/OWNER/REPO/blob/FULL_COMMIT_SHA/docs/guide.md)
```

Push the commit first, and update the link if a later commit changes the file.

**Do NOT clean up worktree** — user needs it alive to iterate on PR feedback.

### Option 3: Keep As-Is

Report the branch name and the preserved worktree path.

**Don't cleanup worktree.**

### Option 4: Discard

Identify the exact branch, reviewed commit, commits at risk and worktree
path. Tell the user which items they selected for removal and which items
will remain. Require the exact typed confirmation `discard`. Stop without it.
Never reset local edits, force deletion or infer permission to remove a
worktree from permission to discard a branch.

## Step 6: Cleanup Workspace

PR and keep choices always preserve the branch and checkout. A normal
checkout needs no worktree cleanup. Preserve detached and harness-owned
worktrees. When leaving a Claude path-entered worktree, use `action: "keep"`.

For a verified merge or confirmed discard, preserve the worktree unless the
user explicitly selected its removal. Follow [guarded cleanup](../../git-worktrees/references/guarded-cleanup.md)
from the main checkout root. Use the [shared guard](../../git-worktrees/scripts/worktree-guard.py)
with the recorded branch, target path and reviewed commit. A failed check
ends cleanup. Report the preserved branch and path.

Delete a branch only when separately authorized, no checkout still uses it,
and its tip still matches the reviewed commit. Use `git branch -d -- "$BRANCH_NAME"`.
If Git refuses, leave the branch and report why. Never escalate to forced
deletion or prune sibling registrations.
