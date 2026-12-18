---
name: flow-executing-plans
description: Use when executing an approved implementation plan inline with review checkpoints
---

# Executing plans

Announce that you are using flow-executing-plans. For independent tasks
where the user has chosen or authorized delegation, use
[subagent-driven development](../flow-subagent-driven-development/SKILL.md).
Respect an existing choice to work inline.

## Review the plan

Read the approved plan. Use the [plan template](../flow-writing-plans/references/plan-template.md)
to identify the goal, global constraints, dependencies and closing checks.
Check for contradictions and ask about unresolved choices before dependent
work. Preserve the user's existing approvals.

Use [git-worktrees](../git-worktrees/SKILL.md) to verify or create isolation.
Never implement on the default branch without explicit user consent.
Resolve the shared workspace with
[`sdd-workspace`](../flow-subagent-driven-development/scripts/sdd-workspace)
from the worktree. Check its `progress.md` against the plan and current tree
before resuming.

## Execute each task

1. Mark the task in progress. Follow its steps and any named skills, keeping
   the global constraints in force. Respect the user's commit policy.
2. Run the task's verification. Inspect failures, address their cause and
   recheck. Report unresolved blockers with the evidence and continue any
   independent work.
3. Honor review checkpoints. A review with concrete evidence of both spec
   compliance and quality on the same requirements and diff covers both
   gates. Resolve gaps and recheck after fixes.
4. Record completion and evidence in the ledger only after the checks pass.
   Revisit the plan when requirements or the approach change.

## Verify the integrated result

As controller, run the plan's closing checks on the final tree. Record each
command, actual exit code and private log path in `progress.md`. Inspect the
results against the plan's expected outcomes. Resolve failures and rerun
affected checks after changes. Report blocked checks as unverified.

Once required checks pass, use [git-finish-branch](../git-finish-branch/SKILL.md)
and honor the user's choice. A successful check grants no permission to merge,
push or activate.
