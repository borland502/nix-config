# Which new tests should stay?

Run this review after the last green cycle and before committing. Inspect the
diff against the starting revision, including untracked tests, parameter rows
and new assertions in existing tests. Limit deletions to your additions unless
the user explicitly requested broader cleanup.

## Require a distinct failure

For each candidate, complete this sentence in concrete terms.

> If `defect` occurred, this check would fail on `observable result`. Without
> this check, everything else would pass because `coverage gap`.

Remove only the candidate from the comparison. For an assertion, count the
other assertions in the same test. For a parameter row, count the other rows.
An exact list comparison already verifies its length. A check for unexpected
writes can still catch a defect that a returned list would hide.

Keep the candidate only when all three parts have convincing answers.

1. **Consequence.** Identify a plausible defect that affects a caller, data
   integrity, access, diagnostics or another documented contract. Lines
   executed, time spent and the number of branches exercised are insufficient.
2. **Evidence.** Exercise the code responsible for that outcome. Check the
   returned result, persisted state, emitted event or meaningful absence of a
   side effect. A test that can pass with the behavior broken needs a better
   assertion.
3. **Unique protection.** Compare against existing tests and the other new
   cases, including integration coverage. Prefer extending the strongest
   reliable test over adding another layer. Combine conditions only when the
   result remains clear and failures stay easy to locate.

When uncertain, run a safe counterexample in an isolated fixture or disposable
checkout. Reintroduce the suspected defect there. Confirm the candidate fails
for that reason, then check whether the remaining tests already catch it.
Discard the deliberate fault and verify the clean diff. If reproducing it is
unsafe, use evidence from the original failure and the other assertions. Keep
unresolved risks explicit.

## Cut, combine or replace

| Candidate | Decision |
| --- | --- |
| Constant, type, export, default, description text or framework behavior | Cut the restatement. Exercise the behavior that depends on it. |
| Exact SQL, source fragments, call order or an entire generated template | Cut internal shape checks. Assert selected rows, committed behavior or effective permissions. |
| Mock-only assertions, debug probes and tests for intermediate steps | Remove them once the outcome is covered. A boundary spy can establish a real rule such as no write after rejection. |
| A separate case per code, branch, fixture or invalid input | Keep a representative per distinct failure. Add a boundary row only when it exposes a different defect. |
| A regression, negative case or integration test | Apply the same three checks. Its category alone grants no exemption. |
| Exact bytes, messages, ordering or configuration required by a consumer | Keep a focused assertion where the representation itself is the contract. Avoid snapshots of unrelated fields. |

For example, an existing database test returns only approved records in order.
Add a denied record to its fixture if needed. Cut an exact SQL assertion and a
mocked duplicate. Keep a separate empty-result case if it proves the consumer
returns an empty list instead of raising an error. A required wire format can
justify a byte comparison even when SQL spelling has no bearing on the result.

## Finish

Remove orphaned setup, helpers, imports and empty groups introduced by this
change. Rerun the full suite and required coverage gates. If coverage falls,
identify the behavior at risk and strengthen the smallest meaningful case.
Respect required thresholds and report any remaining failure. Avoid restoring
redundant assertions just to raise a percentage.

In the completion summary give each cut and its reason in one line. Group
equivalent cases where the reason is identical. Intermediate cases that never
reached a commit need no PR history.
