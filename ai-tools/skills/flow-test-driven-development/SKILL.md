---
name: flow-test-driven-development
description: Use before implementing a feature, bug fix, refactor or behavior change, and when deciding which new tests to keep before a commit or during review.
---

# Test-driven development

For behavior changes, run a test that fails for the intended reason before
writing production code. At the end, retain the smallest set that protects
distinct, meaningful behavior. Writing a test and keeping it are separate
decisions.

## Scope

Use this cycle for each feature, fix and change in behavior. Before refactoring,
establish passing behavior and cover any unprotected contract. If a refactor
changes behavior, drive that change with a failing test.

Follow explicit user direction for prototypes, generated code and configuration.
Confirm any proposed exception to the test-first rule when authorization is
unclear.

Use validation alone for these changes when they introduce no new behavior.

- For migration-only repairs such as renumbering, SQL corrections, indexes,
  constraints or functions, verify application, rollback, schema or existing
  integration coverage as appropriate.
- For reviewer-requested simplification, test pruning or cleanup, run the
  relevant existing checks. Preserve scope when restoring base-branch parity.
- For reverts or branch reconciliation that remove unrelated drift, verify
  the restored behavior and the resulting diff.

State which checks establish the result. Avoid manufacturing a source-text
test to stand in for validation.

## Red, green, refactor

1. **Red.** Identify one observable outcome and a plausible defect. Prefer
   extending an existing test at the nearest reliable boundary. For a bug,
   reproduce the reported symptom. For a new capability, exercise the public
   interface a caller would use. Write the smallest clear failing case.
2. **Verify red.** Run the case. Read the failure. If it passes, inspect the
   fixture and whether the behavior already exists. Correct setup, syntax,
   import and environment failures before counting the result as evidence.
   Record the actual behavioral mismatch.
3. **Green.** Implement the smallest change that satisfies the case. Keep
   speculative options and unrelated cleanup out. If you wrote the behavior
   first, remove only your premature implementation. Start again from a
   failing test without keeping that code as a reference. Preserve other
   people's work.
4. **Verify green.** Run the focused test and the relevant suite. Investigate
   warnings and unexpected output. Fix regressions at the source. Preserve the
   intended assertion when making the test pass.
5. **Refactor.** Improve names, remove duplication and simplify setup with
   tests green. Rerun affected tests. Repeat for the next behavior.

Use real production paths where feasible. Read [testing anti-patterns](testing-anti-patterns.md)
before introducing mocks or test-only hooks. For failures that cross a
boundary, use `code-error-handling`. Verify that the caller's output stays
compatible and operators can trace the original cause without exposing
private data.

## Prune before committing

Apply [the retention review](pruning-tests.md) to every case, parameter row
and assertion added in this change. Leave existing tests intact unless the
user authorized their removal.

Consider removing just the candidate, even a single assertion. Keep it only
if you can name a realistic defect, the observable contract it would break
and why every remaining check, including those in the same test, would miss it.
A red run, a new branch, a coverage increase or a regression label alone
does not earn a permanent test. Merge overlapping checks into the strongest
case. Cut scaffolding and implementation mirrors. Replace weak checks when
they are the only protection for a meaningful behavior.

Check that each changed behavior still has coverage. Remove unused fixtures
and helpers introduced here. Run the full suite and any required coverage
checks after pruning. Verify the selected tests ran.
Report the verification result, any limits and the reason for each cut.
