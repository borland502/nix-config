---
name: flow-regression-audit
description: Use when reviewing a regression script, checking whether a CI gate can pass on broken behavior, or deciding what a green suite proves about a release candidate.
---

# Audit a regression check

Start with the behavior the check claims to protect. Keep the verdict on the
fix separate from the verdict on the test. A valid fix can ship with a test
that would also pass on the broken version.

## Establish the comparison

1. Write down the input, expected result and observable failure. Use the
   relevant acceptance criteria, such as a Jira issue, and verify any linked
   Confluence contract or runbook is current. Flag conflicts and assumptions.
   Keep private material out of public findings.
2. Pin the affected revision, candidate, test harness and fixture versions.
   Verify what CI actually checked out, including any synthetic merge commit.
   When the reproducer lives in another PR, use that same test on both builds.
3. Trace the path from workflow trigger to assertion and failing exit status.
   Check filters, matrix exclusions, skipped tests, empty selections, swallowed
   exit codes and allowed failures. A required job can still run zero cases.
   Check which inputs, expected files and caches each run actually used.

## Try to make the check pass incorrectly

Inspect unfamiliar scripts first. Use disposable fixtures and isolated state
without credentials. Keep shared services and production data out of probes.

- Run the smallest relevant check on the affected revision. Confirm that the
  intended assertion fails. A setup error, timeout or absent fixture leaves
  reproduction unverified.
- Repeat on the candidate with the same inputs and clean state. Record the
  exact command, selected case count, skips, assertion and exit code for each.
  If both pass, investigate fixture drift, stale outputs or a weak assertion.
- Change one meaningful value in a disposable copy while preserving incidental
  properties such as size. Verify the outer command fails too. If the affected
  revision is unavailable, report what this control proves and leave the
  historical regression unverified.
- For a proposed speedup, compare selected cases and failures before timing
  repeated runs under matched conditions. Separate cold and warm cache results.

## Example

An export must preserve every input ID and amount, including zero. The input
is `[(A, 0), (B, 5)]`. The old export returns `[(B, 5), (B, 5)]`. Both have
two rows. A count check passes even though A is missing and B is duplicated.
Compare the expected and actual rows with multiplicity, ignoring order only
if the contract permits. Change B's amount to confirm the check covers values.

## Report the decision

For each claim, give the expected behavior, observations on both revisions,
control result, remaining gap and smallest useful correction. Identify the
exact assertion or workflow step behind a false pass. Separate missing
evidence from a demonstrated defect.

Evaluate human and automated review suggestions against the same observations.
Mark each supported, contradicted or unresolved and explain why. Before posting
an authorized inline review, recheck the current head and existing threads.
Keep findings local when publication is outside the request.
