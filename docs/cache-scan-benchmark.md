# Cache scan benchmarks

The scanner uses Python's built-in SQLite support for a persistent, local
metadata index. The Nix environment also includes DuckDB and Miller (`mlr`)
for working with exported inventories. The scanner runs independently of both.

## Scanning retained files

These end-to-end timings compare the previous JSON index and the SQLite
implementation on private copies of the same 240 retained files (64.9 MB).
Both produced the same evidence in every case. The broad evidence query
returned 313 error observations. On that workload the JSON index occupied
10.58 MB and SQLite occupied 1.13 MB.

| CLI workload | JSON index | SQLite |
| --- | ---: | ---: |
| Broad evidence with a new index | 591 ms | 662 ms |
| Broad evidence with an unchanged index | 496 ms | 490 ms |
| Broad evidence after one transcript append | 520 ms | 540 ms |
| Evidence for one date across all sessions | 687 ms | 335 ms |
| Evidence for one session | 234 ms | 235 ms |

The date query skipped 75 of 80 transcripts and replayed five to recover
82 error observations. A broad evidence query reopens
eligible sources to recover original output and reconcile mirrored events.
That explains why the broad query saw little improvement.

The final warm script inventory took **231 ms versus 807 ms** on a separately
frozen 240-file sample (66.5 MB). SQLite reused the digests and families of
unchanged scripts, including archives. Both versions produced identical
inventory output. The synthetic script inventory took 198 ms versus 611 ms.

The synthetic workload contained 160 transcripts and 120 scripts (2.64 MB).
Median date lookup fell from 397 to 336 ms and single-session lookup from
330 to 236 ms. Cold broad scans took 348 ms with JSON and 382 ms with SQLite.

```sh
python3 scripts/benchmark-cache-scan.py --samples 5
python3 scripts/benchmark-cache-scan.py --samples 5 --real-home "$HOME"
python3 scripts/benchmark-cache-scan.py --samples 5 --case scripts --real-home "$HOME"
```

The harness compares the working tree with a Git revision, prepares separate
private homes for each implementation and alternates execution order. Timings
include CLI startup on macOS arm64 with Python 3.14.10. Cold means the derived
index was absent. The OS file cache stays warm. The incremental case appends
one blank line, changing the source signature without adding an error. The real
sample includes recent Codex sessions and shell and Python scripts, including
archives. Runs report medians and compare CLI output after removing the
implementation-specific index statistics and normalizing temporary paths.

## Queries on exported inventories

The input was a 30-day inventory of 1,292 script paths, 994 distinct content
digests and 15 families. A split at the median modification time put 774 paths
in the earlier group and 518 in the later group. Of the distinct family and
digest pairs in the later group, 31 had a digest seen earlier and 452 had a
new digest. All implementations returned the same grouped counts and join
results in every trial.

| Query and input | 1,292 real paths | 129,200 generated paths |
| --- | ---: | ---: |
| Group families in SQLite | 11.8 ms | 29.9 ms |
| Group families in CSV with Miller `stats1` | 17.3 ms | 32.6 ms |
| Group families in JSONL with Miller `count` | 20.1 ms | 92.8 ms |
| Group families in the same JSONL with streaming jq | 13.0 ms | 368.7 ms |
| Join two CSVs with DuckDB | 50.3 ms | 119.2 ms |
| Import both CSVs into in-memory SQLite and join | 11.3 ms | 291.7 ms |
| Join the two time windows in SQLite using native digests | 11.0 ms | 126.8 ms |

Query the existing SQLite file for the current inventory. Miller took about
a quarter of jq's time on the larger JSONL grouping. DuckDB saved 172 ms over
importing and joining the two larger CSVs in SQLite. Its 8 ms advantage over a
direct SQLite join was small. Both optional tools had
more overhead than SQLite on the smaller inventory.

Use the same group and join operations to count scripts by family in retained
exports, find a helper that reappears after promotion into the project, or
compare which script digests two time windows share. A digest identifies a
copy of a particular script text. Edited variants can have different digests.

### Reproduce the queries

```sh
python3 scripts/benchmark-cache-analytics.py --synthetic
cache-scan --scripts --days 30
python3 scripts/benchmark-cache-analytics.py --database "$(cache-scan --index-path)"
```

The database input uses all previously indexed script rows. To reproduce a
specific window, build a fresh index for that window. Run the comparison
between index refreshes so the direct queries and exports see the same rows.
The harness projects
only family, digest and modification time, and creates temporary CSV and JSONL
files. The larger workload replicates the observed distribution 100 times with
distinct digest namespaces. Its SQLite table has three columns. The generated
CSV and JSONL inputs were 9.7 and 13.1 MB respectively.

Times are medians of five runs in randomized order on macOS arm64 with SQLite
3.51.0, DuckDB 1.5.5, Miller 6.22.0 and jq 1.8.2. Each timing includes
starting the CLI, reading input and capturing output. Export and fixture setup
took 5 ms and 498 ms respectively for the two dataset sizes and are excluded.
The OS file cache was warm after the first pass. DuckDB read the CSV files
directly without downloading an extension. The two dataset sizes establish
results at those sizes only.
