---
name: flow-subagent-driven-development
description: Use when executing implementation plans with independent tasks in the current session
---

# Subagent-driven development

Execute an approved plan in this session with a fresh implementer per task,
task-scoped review of both specification compliance and code quality, then a
whole-branch review. Apply this workflow when independent delegated tasks are
authorized; it does not make every ordinary task require fan-out. Continue
authorized work without repeated approval between tasks.

## Start and recover

Use [git-worktrees](../git-worktrees/SKILL.md) to detect existing isolation before
creating anything. Read the approved plan once and scan for conflicting tasks
or global constraints. Batch genuinely unresolved contradictions for the user
with the relevant plan text; an already approved design needs no new approval.

Resolve the operational workspace with `scripts/sdd-workspace` from this skill
directory and inspect its `progress.md` before dispatch. It uses an already
ignored project path or a stable cache path without changing ignore rules.
After resume or compaction, trust the ledger and git history; do not re-dispatch
completed tasks. Record each task's starting commit before delegation.

## Task loop

1. Run `scripts/task-brief PLAN_FILE N` and check it succeeded. The brief
   includes the plan header and global constraints, then the assigned task.
   Pass its path, worktree, ownership, interfaces and report path to a fresh
   implementer. Require preservation of concurrent work.
2. Answer implementer questions before dependent work. Require implementation,
   appropriate TDD/verification and self-review under the user's commit policy.
   Handle DONE, DONE_WITH_CONCERNS, NEEDS_CONTEXT and BLOCKED explicitly using
   [tiers and status](references/model-tiers-and-status.md).
3. For DONE, require both spec and quality verdicts. Reuse a task review only
   with concrete evidence for both on the same requirements and exact diff.
   Otherwise give the reviewer the brief, report and path printed by
   `scripts/review-package BASE HEAD`. Use the recorded base, never `HEAD~1`.
   For uncommitted work, supply an explicit diff including new files.
4. Resolve every “cannot verify” item against source and requirements. Fix
   supported Critical/Important findings, verify covering tests and re-review
   before the next task. Record Minor findings in the ledger for final triage.
   Do not suppress findings or pre-rate severity in reviewer prompts. Conflicts
   with binding plan text need the user's decision, not a silent contradiction.
5. Append `Task N: complete (commits BASE..HEAD, review clean)` only when the
   evidence supports it. For uncommitted work, record the reviewed diff path
   instead of a commit range. Provide concise progress as you continue.

## Model and review bounds

Select the project role that covers the assignment. Adapt the brief to its
scope and output and assign uncovered checks separately. For every role use
the global model tier, reasoning effort and Fast mode. Check conflicts using
[tiers and status](references/model-tiers-and-status.md) before dispatch.

Use low for a mechanical task with a complete specification, mid for integration,
prose-driven implementation and substantive task review, and high for architecture.
Start the final whole-branch review on mid. After a clean mid round, run a
high-tier confirming review; at most two high passes per branch. Findings go to
one fixer with the complete list, covering tests and report contract; return to
mid after fixes and re-earn high only from a clean round. Escalate unresolved
Critical findings after the second high pass. Do not run expensive review loops
on high or silently discard the accumulated Minor list.

Read [review gates](references/review-gates.md) when preparing reviewers/fixers,
and [file handoffs and progress](references/file-handoffs-and-progress.md) for
artifact contracts and recovery. Pass paths and commit IDs; do not paste whole
reports, plans, diffs or prior-task history into prompts. For fallback roles use the
[implementer](implementer-prompt.md), [task reviewer](task-reviewer-prompt.md) and
[final reviewer](../git-request-review/code-reviewer.md) templates.

## Controller verification

After whole-branch review, the controller runs the plan's closing checks on
the final tree. Record each command, actual exit code and private log path in
`progress.md`. Check actual results against the plan. Resolve failures and rerun affected checks after changes.
Report any blocked checks and withhold completion until required checks pass.

After all gates pass, use [git-finish-branch](../git-finish-branch/SKILL.md).
Merging, pushing or activation still requires the user's actual authorization.
