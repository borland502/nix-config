---
name: sqlmesh-model-tests
description: Use when creating or reviewing SQLMesh YAML model unit tests, refreshing fixtures, or verifying that a model change preserves existing outputs.
---

# SQLMesh model tests

Start with the business rule that could regress. Identify the target from its model name, file or existing suite. If the repository provides a `sqlmesh-test-profile/SKILL.md` in its project skills (including `.claude/skills/`), use it for fixture sourcing, supported revisions, mode flags and reporting. Resolve any remaining ambiguity about the target or expected behavior, then read the model SQL, direct dependencies, neighboring tests, config and pinned version.

## Design the case

- State what one output row represents and which values identify it. Choose the smallest set of records that distinguishes correct from incorrect behavior. Two entities across a period boundary can expose a missing join key or date predicate. Include a missing upstream row when retaining or dropping it is part of the rule.
- Supply a small, fixed fixture for every required direct input under its model name. Preserve key relationships and data types. Quote codes with leading zeros, specify exact decimal types where scale matters, and declare `columns` for empty or ambiguous inputs (with `rows: []` for an empty relation). Keep unit cases reproducible without querying a source at test time.
- For sampled fixtures, check the source, permission to query it and which values are suitable for the destination repository. SQLMesh's `create_test` can bootstrap fixtures from populated upstream tables. Review generated output against an independently calculated expectation before keeping it. [Test generation](https://sqlmesh.readthedocs.io/en/stable/concepts/tests/#automatic-test-generation)
- For time-range filters, set `vars.start` and `vars.end` and place a row just outside the intended interval. Set `vars.execution_time` for rules using the current date or timestamp. An output test checks the model query. If the requirement includes replaying an interval without duplicates, verify materialization separately in a suitable development environment. [Testing time-dependent SQL](https://sqlmesh.readthedocs.io/en/stable/concepts/tests/#freezing-time) · [Incremental model kinds](https://sqlmesh.readthedocs.io/en/stable/concepts/models/model_kinds/)
- Derive expected values from the rule and fixture by hand or a separate calculation. Assert the final rows and their keys. Use `outputs.query.partial: true` to focus on selected columns while still checking row membership and multiplicity. Keep expected fields in query projection order. A full-row case is useful when the complete output is the contract. Add a CTE assertion only when that intermediate rule warrants its own check. [Output comparisons](https://sqlmesh.readthedocs.io/en/stable/concepts/tests/#omitting-columns)

## Example

This daily totals model sums units by item and day. The two same-day records distinguish a sum from a maximum. The next-day record detects a missing upper bound. The model also returns an event count that this case leaves outside its assertions.

```yaml
test_daily_units_respects_window:
  model: demo.daily_units
  vars: {start: '2024-01-01', end: '2024-01-01'}
  inputs:
    demo.events:
      columns: {item_code: VARCHAR, event_day: DATE, units: INT}
      rows:
        - {item_code: '01', event_day: '2024-01-01', units: 2}
        - {item_code: '01', event_day: '2024-01-01', units: 3}
        - {item_code: '02', event_day: '2024-01-01', units: 7}
        - {item_code: '01', event_day: '2024-01-02', units: 50}
  outputs:
    query:
      partial: true
      rows:
        - {item_code: '01', event_day: '2024-01-01', total_units: 5}
        - {item_code: '02', event_day: '2024-01-01', total_units: 7}
```

## Run and report

Use the project's configured runner from its SQLMesh root. For the example, target `sqlmesh test tests/test_daily_units.yaml::test_daily_units_respects_window`. Confirm the test gateway and engine, especially for dialect-specific expressions. Where supported, `test --local` reads local model definitions without fetching remote state. The configured test connection still controls where fixtures execute. Check warnings, skipped cases and the actual executed count before reporting a pass. [Test CLI](https://sqlmesh.readthedocs.io/en/latest/concepts/tests/#testing-using-the-cli)

Keep scenarios the user intentionally removed out of the suite. Report what each case protects and any unverified environment or revision. When audit detection is in scope, exercise the attached audit on controlled data and report that result separately. YAML unit tests do not execute attached audits. [SQLMesh audits](https://sqlmesh.readthedocs.io/en/stable/concepts/audits/)
