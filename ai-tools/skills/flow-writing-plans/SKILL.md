---
name: flow-writing-plans
description: Use when you have a spec or requirements for a multi-step task, before touching code
---

# Writing Plans

## Overview

Write for an engineer new to the codebase. Name the files, interfaces,
implementation steps, tests and verification commands each task needs.
Keep tasks independent where possible and respect the user's commit policy.

**Announce at start:** "I'm using the flow-writing-plans skill to create the implementation plan."

Planning is a **high**-tier role. If this session is on the mid default, switch
up with `/model` (or dispatch the planning to a high-tier subagent) before
designing the plan — this is where the strongest model earns its cost.

**Context:** If working in an isolated worktree, it should have been created via the `nix-config-tools:git-worktrees` skill at execution time.

**If the plan touches live infrastructure** — a deployment, a migration, a
remote host, a cloud stack — read
[ops-deploy-probes](../ops-deploy-probes/SKILL.md) first. It classifies the
target environment and sets the verification budget the tasks below inherit:
on a dev or non-production target, probe the live system to settle an
assumption rather than stacking dry runs, and carry a Measured/Assumed ledger
in the plan.

**Save plans to:** `~/.cache/copilot/YYYY-MM-DD-<repository-or-ticket>-<feature-name>-plan.md`

- (User preferences for plan location override this default)
- Do not commit plans unless the user explicitly requested them as tracked repository deliverables.

## Scope Check

If the spec covers multiple independent subsystems, it should have been broken into sub-project specs during brainstorming. If it wasn't, suggest breaking this into separate plans — one per subsystem. Each plan should produce working, testable software on its own.

## File Structure

Before defining tasks, map out which files will be created or modified and what each one is responsible for. This is where decomposition decisions get locked in.

- Design units with clear boundaries and well-defined interfaces. Each file should have one clear responsibility.
- You reason best about code you can hold in context at once, and your edits are more reliable when files are focused. Prefer smaller, focused files over large ones that do too much.
- Files that change together should live together. Split by responsibility, not by technical layer.
- In existing codebases, follow established patterns. If the codebase uses large files, don't unilaterally restructure - but if a file you're modifying has grown unwieldy, including a split in the plan is reasonable.

This structure informs the task decomposition. Each task should produce self-contained changes that make sense independently.

## Plan and task format

Read the [required plan template](references/plan-template.md) before
writing. Follow its task sizing, header, global constraints, interfaces,
test cycle, controller verification and no-placeholder checklist. Include the [Python selection](../shell-pitfalls/references/tool-selection.md)
in each Python task so it works when dispatched independently.

## Self-Review

After writing the complete plan, look at the spec with fresh eyes and check the plan against it. This is a checklist you run yourself — not a subagent dispatch.

**1. Spec coverage:** Skim each section/requirement in the spec. Can you point to a task that implements it? List any gaps.

**2. Placeholder scan:** Search your plan for red flags — any of the patterns in the template’s “No Placeholders” section. Fix them.

**3. Type consistency:** Do the types, method signatures, and property names you used in later tasks match what you defined in earlier tasks? A function called `clearLayers()` in Task 3 but `clearFullLayers()` in Task 7 is a bug.

If you find issues, fix them inline. No need to re-review — just fix and move on. If you find a spec requirement with no task, add the task.

## Execution Handoff

Share the saved plan path. Follow the user's chosen execution mode.
If the choice is open, offer these options.

- [Subagent-driven development](../flow-subagent-driven-development/SKILL.md)
  for authorized independent tasks, with task reviews covering both
  specification compliance and quality.
- [Inline execution](../flow-executing-plans/SKILL.md) with review checkpoints.

In both modes the controller owns the final checks.
