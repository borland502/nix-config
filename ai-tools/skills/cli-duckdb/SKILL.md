---
name: cli-duckdb
description: Use when querying local CSV, JSON or Parquet files with DuckDB SQL, checking inferred types, or joining multiple files in the DuckDB CLI.
---

# Query files with DuckDB

Use an in-memory database for ad hoc reads. Confirm the files and column
types before joining or aggregating. These commands assume local, trusted
files in the working directory.

```sh
duckdb -json -c "DESCRIBE FROM read_csv('events.csv')"
duckdb -json -c "DESCRIBE FROM read_parquet('teams.parquet')"
duckdb -json -c "SELECT team, outcome FROM read_csv('events.csv') LIMIT 5"
```

If a code such as `007` identifies a record, preserve it as text. Specify
`types = {'code': 'VARCHAR'}` in `read_csv` when inference would change it.
Check that the join key is unique on the lookup side before trusting counts.

```sh
duckdb -json -c "SELECT team, count(*) AS n FROM read_parquet('teams.parquet') GROUP BY team HAVING count(*) > 1 LIMIT 10"
duckdb -json -c "SELECT t.region, count(*) AS events FROM read_csv('events.csv') e LEFT JOIN read_parquet('teams.parquet') t USING (team) GROUP BY t.region ORDER BY events DESC LIMIT 20"
```

If the first query returns duplicates, establish how to handle them before
joining. The left join keeps unmatched events. A null region can also mean
a matched team has no region. Compare the full grouped total with the input
count before limiting the report. `LIMIT` caps output but can still require
a full scan.

Keep paths and data out of generated SQL unless safely quoted. Open
existing databases with `-readonly` for inspection. Use [Miller](../cli-miller/SKILL.md)
for a simple record pipeline.

DuckDB publishes skills for [reading files](https://github.com/duckdb/duckdb-skills/blob/main/skills/read-file/SKILL.md)
and [querying](https://github.com/duckdb/duckdb-skills/blob/main/skills/query/SKILL.md).
These examples use the [local CLI](https://duckdb.org/docs/stable/clients/cli/overview)
without saved connections or remote storage.
