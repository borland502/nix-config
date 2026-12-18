---
name: ops-deploy-probes
description: Use before planning or running a deployment, migration or infrastructure change. Also use before repeating dry runs or when two unexpected failures suggest a missing environmental assumption.
---

# Probe-First Deployment Plans

**Announce at start:** "I'm using the ops-deploy-probes skill to set the
verification budget for this plan."

## Step 1 — Classify the target, and say so out loud

Write the classification into the plan before the first task. Signals:

**Development / non-production** — probe budget applies:

- The environment name or resource tag carries `dev`, `test`, `qa`, `sandbox`,
  `staging`, `scratch`, `tmp`, `demo`, `lab`, `preview`, `ephemeral`, or a
  ticket/branch identifier.
- A hostname from the personal/lab inventory, or any host reachable only from
  the local network.
- A cloud account, project, or subscription designated non-production, or a
  stack whose only consumers are engineers.
- A resource you or your team created for this piece of work and can recreate
  from source.

**Production — or unclassified** — conservative path, no probes without
explicit approval:

- `prod`, `production`, `live`, `main`, a customer-facing domain, or no
  environment marker at all.
- Anything holding data you cannot regenerate, or that other teams consume.
- Shared infrastructure that merely *lives* in a dev account: shared DNS zones,
  shared container registries, shared parameter stores, org-level IAM.

**If you cannot classify it, it is production.** Ask; do not guess. State the
classification and the evidence for it (`the stack name is <name>-dev6`, `the
tag Environment=sandbox`), not just the verdict.

## Step 2 — Measure the non-production target

Use only cheap, reversible probes scoped to this environment. In order of
preference, read live state, run the real read-side call, create and delete a
uniquely named throwaway resource, or execute one real step against a scratch
name and inspect the result. Dry runs can check a template when these probes
leave a question open. They cannot establish how the live platform behaves.

After two unexpected failures, stop retrying variants. Probe the assumption
they shared, subject to the same approvals. See
[probe examples](references/probe-examples.md) for ownership conflicts,
truncated reads, stale artifacts and service limits.

## Step 3 — Guardrails that hold even in dev

The probe budget widens what you may *try*. It does not remove the confirmation
gate on:

- Deleting or overwriting anything holding data you cannot regenerate — a
  database, a bucket with uploads, a volume — even in a dev account.
- Anything other engineers are actively using: a shared dev environment mid-demo,
  a branch deployment someone is testing against.
- Changes whose blast radius leaves the environment: IAM, org policy, DNS at a
  shared zone, network peering, a shared registry tag, a package published to an
  internal or public index.
- Anything that costs materially to create, or that you cannot delete afterward.
- Credentials: probe with the environment's own scoped credentials, never by
  widening a role to make a probe work.

Before any probe that creates or mutates, state in one line: what it creates,
how it is named, how it is deleted, and what happens if the delete fails. If you
cannot write the cleanup step, the probe is not reversible — treat it as a
production action.

## Step 4 — Document the plan

Follow [flow-writing-plans](../flow-writing-plans/SKILL.md). Include the
classification and evidence before the first task, then a **Preflight** task
before any mutation. Give each probe's runnable command and expected output.
For each mutation describe the state after a partial failure and the command
to roll it back or recover.

Label every material claim **Measured** (date, command and observed result)
or **Assumed** (what remains unverified and why). Only report a measurement
you actually took. Keep the [evidence ledger](references/probe-examples.md)
in the handoff or plan under `~/.cache/<agent>/` for review.

## References

- [flow-verification-before-completion](../flow-verification-before-completion/SKILL.md)
  — evidence before assertions, at completion time.
- [flow-systematic-debugging](../flow-systematic-debugging/SKILL.md) — when the
  deployment has already failed and you are diagnosing rather than planning.
- [sec-credentials](../sec-credentials/SKILL.md) — obtain the environment's
  credentials from disk instead of asking or widening a role.
- [shell-pitfalls](../shell-pitfalls/SKILL.md) — quoting and dialect traps that
  make a probe report the wrong answer.
