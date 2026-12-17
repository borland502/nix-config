# Query the cache index

Run `cache-scan --scripts --days 30` to inventory recent scripts, or
`cache-scan --audit --days 30` to scan events and scripts together. Use
`cache-scan --index-path` to print the database location without starting a
scan. It defaults to `$XDG_CACHE_HOME/agent-scan-index/scan.sqlite3`, with
`~/.cache` as the fallback cache directory.
Use `cache-scan --audit --limit 0` to refresh the index and print counts
without command or path examples.

## Find recurring scripts

```sh
db=$(cache-scan --index-path)
sqlite3 -readonly -header -column "$db" '
  SELECT family, count(*) AS files, count(DISTINCT digest) AS distinct_scripts
  FROM script_artifacts
  WHERE mtime >= unixepoch() - 30 * 86400
  GROUP BY family
  ORDER BY files DESC, family'
```

`files` counts paths, including archived copies. The digest identifies the
decoded script text, so copies with different compression can match. Compare
the two counts to distinguish a family with many different scripts from a
family with repeated copies of a few scripts. The CLI deduplicates digests
across the whole inventory before assigning each to one family. A digest may
appear in multiple families in the SQL table when its filenames differ.

## Find sessions with repeated errors

```sh
sqlite3 -readonly -header -column "$db" "
  SELECT agent, tool, count(*) AS observations,
         count(DISTINCT session) AS sessions
  FROM event_metadata
  WHERE parser LIKE 'native:%' AND kind = 'error'
    AND timestamp >= unixepoch() - 7 * 86400
  GROUP BY agent, tool
  ORDER BY observations DESC, agent, tool
  LIMIT 10"
```

Each row of `event_metadata` represents an observation in one source. A
mirrored transcript can contain another observation of the same execution.
The table also includes hook observations and heuristic log signals, each with
its own parser identifier. Use `cache-scan --session ID --evidence --limit 3`
to inspect reconciled native failures and their original source lines.

## Compare private exports

For a single refresh, query SQLite directly. To compare two inventories across
cache retention or a change to a helper, keep a projection in a private
directory on each date. This export limits the columns and the time window.

```sh
sqlite3 -readonly -header -csv "$db" '
  SELECT family, hex(digest) AS digest FROM script_artifacts
  WHERE mtime >= unixepoch() - 30 * 86400' > earlier.csv
```

To count paths in that CSV by family, run
`mlr --csv count -g family -o files then sort -nr files earlier.csv`.
To find distinct family and digest pairs in a later export that also occurred
in the earlier one, run the following from the private directory. Both inputs
are CSV files, so DuckDB can run the join without a database extension.

```sh
duckdb -csv -c "
  SELECT DISTINCT n.family, n.digest
  FROM read_csv('later.csv', all_varchar=true) n
  SEMI JOIN read_csv('earlier.csv', all_varchar=true) o USING (digest)
  ORDER BY n.family, n.digest"
```

## Coverage and recovery

The index reflects inputs visited by previous scans. A nightly
`cache-scan --audit --limit 0` job refreshes the last 30 days at 03:47. Run
the relevant scan before querying it, and apply the desired time window in SQL. A focused scan
can leave other sessions at their earlier refresh times. Paths, session IDs and
timestamps can identify work, so keep exports private and share aggregates
when possible. Commands, outputs and prompt text stay in the source logs.

The first scan creates the index from retained source files. An existing
`events.json` from older versions is left in place. When the database is
unavailable, the scanner prints `index unavailable; using fresh source
evidence` and reads the source files directly. A sandbox that cannot write to
the index directory causes this. On darwin, Home Manager adds that directory to
Codex's `sandbox_workspace_write.writable_roots`. If `config.toml` already has
that table, activation reports the missing root and leaves the file unchanged. To rebuild a damaged
index, stop scans, move `scan.sqlite3` and any matching SQLite journal, WAL
and SHM files together into a private backup directory, then run the scan again.
