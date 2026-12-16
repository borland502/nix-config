"""Compare local analytics CLIs; temporary projections contain no paths or bodies.

Example: python3 scripts/benchmark-cache-analytics.py --database /path/to/scan.sqlite3
Use --synthetic for a public, self-contained example. No extension is installed.
"""

import argparse
import csv
import hashlib
import io
import json
import platform
import random
import sqlite3
import statistics
import subprocess
import tempfile
import time
from contextlib import closing
from pathlib import Path


def command(args, *, stdin=None):
    result = subprocess.run(
        args, input=stdin, text=True, capture_output=True, check=True
    )
    return result.stdout


def csv_rows(output):
    return list(csv.DictReader(io.StringIO(output)))


def prepare(root, rows, factor, direct_database=None):
    """Export only family, digest and time; scaling creates new stable identifiers."""
    database = direct_database or root / "inventory.sqlite3"
    db = None
    if direct_database is None:
        db = sqlite3.connect(database)
        db.execute(
            "CREATE TABLE script_artifacts (family TEXT, digest BLOB, mtime REAL)"
        )
    midpoint = sorted(row[2] for row in rows)[len(rows) // 2]
    files = [root / name for name in ("all.csv", "all.jsonl", "older.csv", "newer.csv")]
    with (
        files[0].open("w", newline="") as all_csv,
        files[1].open("w") as all_json,
        files[2].open("w", newline="") as older,
        files[3].open("w", newline="") as newer,
    ):
        writers = [csv.writer(f) for f in (all_csv, older, newer)]
        for writer in writers:
            writer.writerow(("family", "digest"))
        for replica in range(factor):
            for family, digest, mtime in rows:
                value = (
                    digest
                    if factor == 1
                    else hashlib.sha256(digest + replica.to_bytes(8, "big")).digest()
                )
                row = (family, value.hex())
                writers[0].writerow(row)
                all_json.write(json.dumps(dict(zip(("family", "digest"), row))) + "\n")
                writers[1 if mtime <= midpoint else 2].writerow(row)
                if db is not None:
                    db.execute(
                        "INSERT INTO script_artifacts VALUES (?, ?, ?)",
                        (family, value, mtime),
                    )
    if db is not None:
        db.commit()
        db.close()
    return database, files, midpoint


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    inputs = parser.add_mutually_exclusive_group(required=True)
    inputs.add_argument("--database", type=Path)
    inputs.add_argument("--synthetic", action="store_true")
    parser.add_argument(
        "--scale", type=int, default=100, help="deterministic replication factor"
    )
    parser.add_argument("--repeats", type=int, default=5)
    args = parser.parse_args()
    if args.scale < 2 or args.repeats < 1:
        parser.error("scale must be >= 2 and repeats >= 1")

    if args.synthetic:
        rows = [
            (
                "family-" + str(i % 7),
                hashlib.sha256(str(i % 130).encode()).digest(),
                float(i),
            )
            for i in range(200)
        ]
    else:
        uri = args.database.resolve().as_uri() + "?mode=ro"
        with closing(sqlite3.connect(uri, uri=True)) as db:
            rows = db.execute(
                "SELECT family, digest, mtime FROM script_artifacts ORDER BY mtime, path"
            ).fetchall()
    if len(rows) < 2:
        raise ValueError("inventory must contain at least two rows")

    versions = {
        tool: command([tool, "--version"]).strip().splitlines()[0]
        for tool in ("sqlite3", "duckdb", "mlr", "jq")
    }
    result = {
        "versions": versions,
        "system": {
            "os": platform.system(),
            "release": platform.release(),
            "machine": platform.machine(),
        },
        "repeats": args.repeats,
        "datasets": [],
        "method": "wall time includes process startup, input reads and output capture; exports and scaled DB preparation excluded; cache warm after first pass; randomized order; no SQLite DuckDB extension",
    }
    with tempfile.TemporaryDirectory(prefix="cache-analytics-") as tmp:
        for label, factor in (("inventory", 1), ("scaled", args.scale)):
            root = Path(tmp) / label
            root.mkdir()
            direct = args.database.resolve() if factor == 1 and args.database else None
            preparation_start = time.perf_counter()
            database, (all_csv, all_json, older, newer), midpoint = prepare(
                root, rows, factor, direct
            )
            preparation_seconds = time.perf_counter() - preparation_start
            # Explicit all-varchar avoids inference changing identifier semantics.
            read = lambda p: (
                "read_csv('"
                + str(p).replace("'", "''")
                + "', header=true, all_varchar=true)"
            )
            join_sql = (
                "WITH old AS (SELECT DISTINCT digest FROM older), "
                "new AS (SELECT DISTINCT family, digest FROM newer) "
                "SELECT new.family, count(*) AS total, "
                "sum(CASE WHEN old.digest IS NOT NULL THEN 1 ELSE 0 END) AS shared, "
                "sum(CASE WHEN old.digest IS NULL THEN 1 ELSE 0 END) AS novel "
                "FROM new LEFT JOIN old ON new.digest = old.digest GROUP BY new.family ORDER BY new.family;"
            )
            duck_sql = (
                "CREATE VIEW older AS SELECT * FROM "
                + read(older)
                + "; CREATE VIEW newer AS SELECT * FROM "
                + read(newer)
                + "; "
                + join_sql
            )

            def dot_quote(path):
                return '"' + str(path).replace("\\", "\\\\").replace('"', '\\"') + '"'

            sqlite_sql = (
                f".mode csv\n.import --csv {dot_quote(older)} older\n.import --csv {dot_quote(newer)} newer\n.headers on\n"
                + join_sql
            )
            direct_join_sql = (
                f"WITH older AS (SELECT family, digest FROM script_artifacts WHERE mtime <= {midpoint!r}), "
                f"newer AS (SELECT family, digest FROM script_artifacts WHERE mtime > {midpoint!r}), "
                + join_sql.removeprefix("WITH ")
            )
            group_sql = "SELECT family, count(*) AS count FROM script_artifacts GROUP BY family ORDER BY family;"
            jobs = {
                "group_sqlite_direct": (
                    [
                        "sqlite3",
                        "-readonly",
                        "-header",
                        "-csv",
                        str(database),
                        group_sql,
                    ],
                    None,
                ),
                "group_miller_csv": (
                    [
                        "mlr",
                        "--csv",
                        "stats1",
                        "-a",
                        "count",
                        "-f",
                        "digest",
                        "-g",
                        "family",
                        str(all_csv),
                    ],
                    None,
                ),
                "group_miller_jsonl": (
                    [
                        "mlr",
                        "--ijsonl",
                        "--ocsv",
                        "stats1",
                        "-a",
                        "count",
                        "-f",
                        "digest",
                        "-g",
                        "family",
                        str(all_json),
                    ],
                    None,
                ),
                "group_miller_count_jsonl": (
                    [
                        "mlr",
                        "--ijsonl",
                        "--ocsv",
                        "count",
                        "-g",
                        "family",
                        str(all_json),
                    ],
                    None,
                ),
                "group_jq_jsonl": (
                    [
                        "jq",
                        "-nr",
                        "reduce inputs as $r ({}; .[$r.family] += 1) | to_entries[] | [.key,.value] | @csv",
                        str(all_json),
                    ],
                    None,
                ),
                "join_duckdb_csv": (
                    ["duckdb", "-csv", "-header", "-c", duck_sql],
                    None,
                ),
                "join_sqlite_import_csv": (["sqlite3", ":memory:"], sqlite_sql),
                "join_sqlite_direct": (
                    [
                        "sqlite3",
                        "-readonly",
                        "-header",
                        "-csv",
                        str(database),
                        direct_join_sql,
                    ],
                    None,
                ),
            }
            samples = {name: [] for name in jobs}
            reference = {}
            order = list(jobs)
            rng = random.Random(20261216)
            for _ in range(args.repeats):
                rng.shuffle(order)
                for name in order:
                    cmd, stdin = jobs[name]
                    start = time.perf_counter()
                    output = command(cmd, stdin=stdin)
                    samples[name].append(time.perf_counter() - start)
                    if name == "group_jq_jsonl":
                        parsed = sorted(
                            (row[0], int(row[1]))
                            for row in csv.reader(io.StringIO(output))
                        )
                    else:
                        parsed_rows = csv_rows(output)
                        if name.startswith("group_"):
                            key = (
                                "digest_count"
                                if name in ("group_miller_csv", "group_miller_jsonl")
                                else "count"
                            )
                            parsed = sorted(
                                (row["family"], int(row[key])) for row in parsed_rows
                            )
                        else:
                            parsed = sorted(
                                (
                                    row["family"],
                                    *(
                                        int(row[k])
                                        for k in ("total", "shared", "novel")
                                    ),
                                )
                                for row in parsed_rows
                            )
                    category = "group" if name.startswith("group_") else "join"
                    if category in reference and parsed != reference[category]:
                        raise ValueError(f"result mismatch for {label}: {name}")
                    reference[category] = parsed
            assert sum(x[1] for x in reference["group"]) == len(rows) * factor
            shared = sum(x[2] for x in reference["join"])
            novel = sum(x[3] for x in reference["join"])
            assert shared and novel, "both shared and new hashes must be represented"
            result["datasets"].append(
                {
                    "name": label,
                    "rows": len(rows) * factor,
                    "older_rows": sum(1 for _, _, t in rows if t <= midpoint) * factor,
                    "newer_rows": sum(1 for _, _, t in rows if t > midpoint) * factor,
                    "preparation_seconds": round(preparation_seconds, 6),
                    "bytes": {
                        p.name: p.stat().st_size
                        for p in (all_csv, all_json, older, newer)
                    },
                    "group_count": len(reference["group"]),
                    "join_groups": len(reference["join"]),
                    "join_shared_family_hashes": shared,
                    "join_new_family_hashes": novel,
                    "all_results_equal": True,
                    "median_seconds": {
                        k: round(statistics.median(v), 6) for k, v in samples.items()
                    },
                }
            )
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
