# Choosing a deployment probe

Apply the [classification and guardrails](../SKILL.md) before probing.

## Common dry-run failures

- **The platform enforces its own bookkeeping, not physical reality.** A
  uniqueness or ownership guard can be enforced against a control-plane record
  that outlives the object. Deleting the object out of band does not free the
  name. *Probe: create a throwaway stack/resource that reproduces the conflict
  and read the exact error.*
- **Paginated reads truncate silently.** A `describe-*` call returned 100 of 128
  resources; the missing 28 were the ones that mattered, and nothing in the
  output said it was partial. *Probe: use the paginating `list-*` call, then
  assert the count against an independently-known total before planning on it.*
- **A found artifact is not necessarily the current artifact.** A template,
  manifest, or asset bundle recovered from a bucket or cache can be semantically
  stale while looking authoritative. *Probe: re-synthesize or re-render it now
  and diff against what you found.*
- **Request/size/shape limits bite at execution, not at validation.** Body-size
  ceilings, resource-count ceilings, and unsupported-resource-type lists are
  enforced by the service, not by your local validator. *Probe: submit the real
  request in a non-executing mode the service itself provides, or against a
  scratch target, and read its rejection.*
- **Repeated failure means the model is wrong, not the luck.** After two
  attempts that failed for reasons you did not predict, stop retrying variants.
  The next action is a probe aimed at the assumption all the attempts shared.

## Evidence ledger example

```markdown
- **Measured** (2026-09-03): `aws cloudformation list-stack-resources --stack-name <s>`
  → 128 resources; the earlier `describe-stack-resources` capture had 100.
  Mapping must use the 128.
- **Assumed**: the nested stack's outputs are stable across the deploy.
  Not verified — a probe would require the deploy itself.
```

## Anti-patterns

- Stacking a third dry run to answer a question a `list` call would answer.
- Treating "the diff looks right" as verification of anything but the diff.
- Planning against the repository's template when the deployed template is
  reachable and may differ.
- Reporting a probe you did not run, or a count you did not read, as measured.
- Widening the classification to justify a probe: a shared dev environment that
  other people are using is not yours to experiment on.
- Running a probe in production because the dev environment was inconvenient.
