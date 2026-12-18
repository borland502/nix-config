# Step 1: Create Isolated Workspace

**Location is chosen first, on every harness. Then the worktree is created.
Then the session is bound to it.** Do these three sub-steps in order.

Every harness must land worktrees in the *same* directory, so a native tool
that also picks the location is used only for the binding in Step 1c — never to
place the directory. A harness-chosen location is what splits one repository's
worktrees across `.claude/worktrees/`, a per-harness cache, and the repo, until
no tool and no human can see them all in one place.

## 1a. Directory Selection

Follow this priority order. Explicit user preference always beats observed filesystem state.

1. **Check your instructions for a declared worktree directory preference.**
   Use it unless it is repository-local and `git check-ignore -q` does not
   confirm it is already ignored. Reject an unignored repository-local
   preference; do not alter repository ignore rules.

2. **`.worktrees/` at the repository root — the default.** Use it whenever
   `git check-ignore -q .worktrees` succeeds, and **create it if it does not
   exist yet**; an ignored directory is safe to create, and waiting for someone
   else to create it first is what scattered these worktrees to begin with.
   `.worktrees/` is ignored globally here (`~/.config/git/ignore`, set by
   `programs.git.ignores` in the nix-config repo), so this normally succeeds in
   every repository, including ones whose own `.gitignore` says nothing.

   If a repository somehow un-ignores it, fall back to `worktrees/` only when
   `git check-ignore -q worktrees` succeeds and it already exists.

3. **Otherwise, outside the repository:**
   `${XDG_CACHE_HOME:-$HOME/.cache}/git-worktrees/<repository>-<root-hash>`.
   The shared guard calculates the physical root and collision-safe cache
   location itself. This path is deliberately harness-neutral: a Claude session
   and a Copilot session working the same repository must arrive at the same
   directory, so it is never `.../claude/...` or `.../copilot/...`.

**Why critical:** A repository-local worktree must already be ignored to
prevent accidental tracking. Cache fallback preserves that safety without
modifying repository files.

**This directory is also what the editor uses.** The
`jackiotyu.git-worktree-manager` VS Code extension is configured to propose
`$BASE_PATH/.worktrees/$REF_NAME` (see
`home-manager/lib/code-editor-user-settings.nix`), so a worktree made by hand
in the editor lands beside the ones made here. Changing the priority above
without changing that setting re-splits them.

## 1b. Create the Worktree

Run the [shared guard](../scripts/worktree-guard.py) from the main checkout
root through the approved project environment. Resolve `GUARD` to the absolute
path of that script in the trusted skill installation. Use the repository's
[Python interpreter](../../shell-pitfalls/references/tool-selection.md).

Check the intended starting point against local history first. A remote base
can omit local commits. Use the requested starting revision or the current
local HEAD by default. Pass each required local commit as a separate
`--expect` argument. Omit it only when no specific commit is expected.
Supply `--location "$PREFERRED_LOCATION"` only for a declared parent directory.

```bash
"$PYTHON_BIN" "$GUARD" create "$BRANCH_NAME" --base "$START_REVISION" \
  --expect "$EXPECTED_LOCAL_COMMIT"
```

The guard resolves the base once, checks ancestry before creating anything,
then creates the branch at that exact commit. It verifies the physical path,
registration, repository, branch and HEAD. If the guard fails, stop and inspect
the failure. Never reset or remove a partially created checkout automatically.

Record the main checkout, printed absolute `WORKTREE_PATH`, branch and HEAD.
Confirm these match the request before binding. Local uncommitted edits stay
in the original checkout. Use the absolute worktree path for every later
command since a terminal `cd` does not persist across invocations.

## 1c. Bind the Session to It

The worktree now exists at the shared location. If your harness has a native
worktree tool, use it here — to **enter** the directory Step 1b just created,
never to create one of its own.

**Claude Code (`EnterWorktree`):** pass `path`, never `name`.

```text
EnterWorktree(path="<WORKTREE_PATH printed by Step 1b>")
```

`name` creates a *new* worktree under `.claude/worktrees/` and ignores your
chosen location entirely — that is the split this skill exists to prevent.
`path` moves the session into an existing worktree and only requires the path
to appear in `git worktree list`, which Step 1b guarantees. Two consequences
worth knowing:

- Entry by `path` must happen from the launch directory, before any other
  worktree switch this session. Once the session has switched worktrees, later
  `path` targets are restricted to `.claude/worktrees/`.
- `ExitWorktree` will **not** remove a worktree entered by `path`; use
  `action: "keep"` to return. Use the [guarded cleanup](guarded-cleanup.md)
  procedure only with explicit removal authorization.

**Copilot CLI and anything else with no native worktree tool:** there is
nothing to bind. Use the printed `WORKTREE_PATH` as the explicit working
directory for every later call, as above.

Either way both harnesses are now working in the same directory, and the VS
Code extension lists and creates alongside them.
