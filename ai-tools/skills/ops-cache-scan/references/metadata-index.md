# Query the cache index

Run `cache-scan --scripts --days 30` to inventory recent scripts, or
`cache-scan --audit --days 30` to scan events and scripts together. Use
`cache-scan --index-path` to print the database location without starting a
scan. It defaults to `$XDG_CACHE_HOME/agent-scan-index/scan.sqlite3`, with
`~/.cache` as the fallback cache directory.
Use `cache-scan --audit --limit 0` to refresh the index and print counts
without command or path examples.

## Search retained history

Use `cache-scan --history stats` to check the last refresh and coverage.
Run `cache-scan --history refresh` for a new snapshot. The standard nightly
`cache-scan --audit --limit 0` also refreshes history. This separate
`history.sqlite3` lives beside `scan.sqlite3`. Its refresh has no date cutoff
and reuses unchanged sources. Searches use the last completed snapshot.

```sh
cache-scan --history search --kind request --oldest --limit 5
cache-scan --history search review --kind request --with-answer
cache-scan --history search --agent claude --kind message --with-answer
cache-scan --history search handoff --kind document
cache-scan --history search --session PREFIX --json
```

Search matches every supplied word in the same record, ignoring case and
splitting punctuation. Add `--on YYYY-MM-DD` or `--year YYYY` for local dates.
The default returns ten recent source locations. Use `--count` for totals.
JSON Lines include source lines and byte offsets. Only use `--preview` for
a focused lookup. It reads private text from matching source lines, checks
the indexed fingerprint and displays at most 180 characters per message.
Avoid printing previews to public logs.

- `request` covers Claude input history with native fallback for missing
  sessions, top-level Codex user messages and Copilot user events after
  removing known automated senders. Slash commands are separate.
- `message` includes additional Claude transcript records. `input` contains
  Codex input history. These can overlap requests. Keep counts separate.
- `answer` and `edit` locate recorded replies and successful file edits.
  `--with-answer` returns the next recorded answer in the same session and
  turn when those identifiers are available. For Claude, use `--kind message`
  for native parent links when input history has no turn information.
- `document`, `script`, `log` and `file` search retained artifact paths,
  including archived names. File dates are modification times, which may
  predate local activity. A script path is not evidence of execution.

The index stores paths, identifiers, timestamps and keyed word fingerprints.
Keep `history.sqlite3` with its private `history.key` and encrypt backups.
See `sync-to-gdrive` in `~/.config/instructions/agent-reference.md` for
recovery and checksum verification. To rebuild, stop scans and move the pair
plus any matching SQLite journal files to a private directory before refreshing.
The original logs supply message text. Use the existing evidence modes for
failure analysis.

### Search across machines

Run `cache-scan --history search WORD --include-snapshot DIR` with a verified
snapshot directory. Repeat the flag for additional snapshots. Each must have
a private directory (0700) and files (0600). The local index stays active and
refreshes independently. Restored indexes open read-only. The query uses
each index's key and applies ordering and limits to the combined hits.

Results list the source indexes. Identical record fingerprints with the same
key count once. Different keys can represent the same request, so counts
across independent installations can overlap. Restored paths are references
to the original computer. Only local hits can show previews.

## Compare script modification dates

```sh
cache-scan --scripts --compare 2026-01-01 2026-01-31 2026-02-01 2026-02-28
cache-scan --scripts --compare 2026-01-01 2026-01-31 2026-02-01 2026-02-28 --json --limit 0
```

Each pair of dates includes both endpoints in local time. The scanner checks
retained paths once and reuses metadata for unchanged files. Older files may
have expired. Modification dates can predate local activity or reflect copying
or compression. They do not establish when a script ran.

- `candidates` counts matching files, including `.zst` copies. `unique` counts
  distinct decoded script bodies. `duplicates` counts copies beyond the first.
  `shared_digests` counts bodies present in both windows. Overlapping windows
  can count the same path twice.
- `active_days` counts dates with at least one matching file. `root` counts
  files directly under a cache root and `nested` counts all deeper files.
  `largest_subtree_share` divides the largest first-level directory's file
  count by all candidates in that row. Separate cache roots have separate
  directories. JSON uses a fraction and text uses a percentage. Empty rows
  have zero counts and a zero share.
- `--limit N` shows the same top N families in both windows, ranked by combined
  file count. Zero keeps totals only. Each family counts its own distinct
  bodies. A renamed copy may fall into another family. Totals deduplicate
  across all families, including those outside the limit.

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
family with repeated copies of a few scripts. The default `--scripts` view deduplicates digests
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
