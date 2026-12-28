---
name: cli-miller
description: Use when working with Miller (mlr) to filter, group, summarize or convert CSV, TSV or JSON Lines records.
---

# Summarize records with Miller

Check `mlr --version` and `mlr count --help` before borrowing syntax. Miller's
[agent skill](https://miller.readthedocs.io/en/main/agent-skill/) describes
tools for inspecting a schema and validating expressions. The CLI can check
a small sample locally without starting a server.

Suppose `events.csv` records a team and an outcome for each event.
Inspect field names before writing a filter. Use a non-sensitive sample.

```sh
mlr --icsv --ojson head -n 3 events.csv
mlr --icsv --ojson head -n 20 then filter 'is_present($outcome) && $outcome == "failed"' then count -g team events.csv
```

Put format flags before the first verb and the input file after the last.
Single quotes protect field references from shell expansion. Here `head`
bounds the input to the test. Compare its counts with the sample, then
remove the sampling step for the actual totals.

```sh
mlr --icsv --ojson filter 'is_present($outcome) && $outcome == "failed"' then count -g team then sort -nr count events.csv
```

The result counts failed events per team, including teams with commas in
their names. Teams with zero failures have no row. Check missing group keys
and inferred types before interpreting totals. If the sample fails, isolate
the first failing verb and read its help. Keep source files intact and
write any requested result to a separate destination.

Use [DuckDB](../cli-duckdb/SKILL.md) for SQL over several files or Parquet.
See the [Miller verb reference](https://miller.readthedocs.io/en/main/reference-verbs/)
for more operations.
