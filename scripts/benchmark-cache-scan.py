#!/usr/bin/env python3
"""Compare cache-scan CLIs with isolated copies of identical retained inputs.

Run from the checkout: python3 scripts/benchmark-cache-scan.py --samples 5
The baseline revision must exist in local git history. Optionally pass
--real-home HOME to copy a bounded, private local input subset (recent Codex
sessions and cache scripts), in addition to the generated fixture.
Only aggregate counts, byte sizes, parity and timings are printed; the temporary
copies and all scanner indexes are removed on exit. Requires git and zstd.
"""

import argparse
import datetime as dt
import json
import os
import platform
import shutil
import statistics
import subprocess
import sys
import tarfile
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CLI = Path("chezmoi/dot_local/bin/executable_cache-scan")


def fixture(home):
    now = dt.datetime.now().astimezone()
    sessions = home / ".config/codex/sessions"
    scripts = home / ".cache/codex"
    sessions.mkdir(parents=True)
    scripts.mkdir(parents=True)
    for i in range(160):
        stamp = (now if i % 10 == 0 else now - dt.timedelta(days=3)).isoformat()
        rows = [{"type": "session_meta", "payload": {"id": f"fixture-{i:04}"}}]
        for j in range(40):
            call = f"call-{j}"
            rows.extend(
                [
                    {
                        "timestamp": stamp,
                        "type": "response_item",
                        "payload": {
                            "type": "function_call",
                            "name": "exec_command",
                            "call_id": call,
                            "arguments": {"cmd": f"fixture command {i} {j}"},
                        },
                    },
                    {
                        "timestamp": stamp,
                        "type": "response_item",
                        "payload": {
                            "type": "function_call_output",
                            "call_id": call,
                            "output": {
                                "exit_code": int(j % 10 == 0),
                                "output": "fixture error" if j % 10 == 0 else "ok",
                            },
                        },
                    },
                ]
            )
        (sessions / f"fixture-{i:04}.jsonl").write_text(
            "\n".join(map(json.dumps, rows)) + "\n"
        )
    for i in range(120):
        content = (
            f"# fixture {i}\ngh api fixture-{i}\n".encode() + b"# benchmark data\n" * 80
        )
        path = scripts / f"github-review-{i:04}.sh"
        if i % 3 == 0:
            path = path.with_suffix(".sh.zst")
            content = subprocess.run(
                ["zstd", "-q", "-c"], input=content, capture_output=True, check=True
            ).stdout
        path.write_bytes(content)


def real_subset(source, dest):
    # Copy the most recent bounded subset before either implementation runs.
    # Explicit roots may be symlinks; rglob does not follow directory symlinks
    # below those roots. No index or source content is printed.
    roots = [
        (source / ".config/codex/sessions", ".config/codex/sessions", "*.jsonl", 80),
        (source / ".cache/codex", ".cache/codex", "*.py*", 80),
        (source / ".cache/codex", ".cache/codex", "*.sh*", 80),
    ]
    for base, relative, pattern, cap in roots:
        candidates = sorted(
            (p for p in base.rglob(pattern) if p.is_file() and not p.is_symlink()),
            key=lambda p: p.stat().st_mtime_ns,
            reverse=True,
        )[:cap]
        for src in candidates:
            target = dest / relative / src.relative_to(base)
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, target)


def env_for(home):
    env = os.environ.copy()
    for key in (
        "CODEX_HOME",
        "CLAUDE_CONFIG_DIR",
        "COPILOT_HOME",
        "CACHE_DIR",
        "AGENT_CACHE_CAPTURE_ROOT",
        "AGENT_TOOLS_LIB",
    ):
        env.pop(key, None)
    env.update(
        HOME=str(home),
        XDG_CONFIG_HOME=str(home / ".config"),
        XDG_CACHE_HOME=str(home / ".cache"),
    )
    return env


def scan(repo, home, args):
    start = time.perf_counter()
    result = subprocess.run(
        [str(repo / CLI), *args], env=env_for(home), capture_output=True, check=False
    )
    elapsed = time.perf_counter() - start
    if result.returncode:
        raise RuntimeError(
            f"scanner failed with exit status {result.returncode} for {args}"
        )
    if b"index unavailable" in result.stderr:
        raise RuntimeError("scanner fell back because its index was unavailable")
    return elapsed, result.stdout


def normalize(output, home, json_mode):
    text = output.decode().replace(str(home), "<HOME>")
    if json_mode:
        data = json.loads(text)
        data.pop("index", None)
        return json.dumps(data, sort_keys=True, ensure_ascii=False)
    return text


def run_case(label, fixture_home, repos, work, samples, args, mode):
    homes = {}
    for name in repos:
        home = work / f"{label}-{mode}-{name}"
        shutil.copytree(fixture_home, home)
        homes[name] = home
    durations = {name: [] for name in repos}
    parity = True
    output_bytes = {}
    observations = None
    counters = {}
    for trial in range(samples):
        outputs = {}
        # Alternate ordering to reduce systematic page-cache bias.
        order = list(repos) if trial % 2 == 0 else list(reversed(repos))
        for name in order:
            home = homes[name]
            index = home / ".cache/agent-scan-index"
            if mode == "cold":
                shutil.rmtree(index, ignore_errors=True)
            elif mode == "incremental":
                if trial == 0:
                    scan(repos[name], home, args)
                sessions = sorted((home / ".config/codex/sessions").rglob("*.jsonl"))
                if sessions:
                    with sessions[0].open("a") as f:
                        f.write("\n")
            elif trial == 0:
                scan(repos[name], home, args)
            elapsed, output = scan(repos[name], home, args)
            durations[name].append(elapsed)
            output_bytes[name] = len(output)
            if "--json" in args:
                evidence = json.loads(output)
                observations = evidence.get("error_observations")
                counters[name] = {
                    key: value
                    for key, value in evidence.get("index", {}).items()
                    if isinstance(value, (int, float)) and not isinstance(value, bool)
                }
            outputs[name] = normalize(output, home, "--json" in args)
        parity &= outputs["baseline"] == outputs["candidate"]
    index_bytes = {
        name: sum(
            p.stat().st_size
            for p in (home / ".cache/agent-scan-index").rglob("*")
            if p.is_file()
        )
        for name, home in homes.items()
    }
    return {
        "case": mode,
        "samples": samples,
        "baseline_median_seconds": round(statistics.median(durations["baseline"]), 4),
        "candidate_median_seconds": round(statistics.median(durations["candidate"]), 4),
        "output_bytes_last_sample": output_bytes,
        "index_bytes_last_sample": index_bytes,
        "index_counters_last_sample": counters,
        "error_observations": observations,
        "substantive_output_equal": parity,
    }


def focused_session(source):
    fallback = None
    for path in sorted((source / ".config/codex/sessions").rglob("*.jsonl")):
        session = None
        failure = False
        with path.open(errors="replace") as stream:
            for line in stream:
                try:
                    record = json.loads(line)
                    if record.get("type") == "session_meta" and record.get(
                        "payload", {}
                    ).get("id"):
                        session = record["payload"]["id"]
                    if '"exit_code": 1' in line or '"is_error": true' in line:
                        failure = True
                except (ValueError, AttributeError):
                    continue
        if session and failure:
            return session
        fallback = fallback or session
    return fallback


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--baseline",
        default="fbcc5cd731c36ef389ef9bff58e8048a943893df",
        help="git revision for the baseline (defaults to the last JSON-index scanner)",
    )
    parser.add_argument("--samples", type=int, default=5)
    parser.add_argument(
        "--case",
        action="append",
        choices=("cold", "warm", "incremental", "scripts", "date", "focused"),
        help="benchmark only this case; repeat to select multiple cases (default: all)",
    )
    parser.add_argument(
        "--real-home", type=Path, help="copy a bounded retained subset from this home"
    )
    opts = parser.parse_args()
    if opts.samples < 1:
        parser.error("--samples must be positive")
    with tempfile.TemporaryDirectory(prefix="cache-scan-bench-") as tmp:
        work = Path(tmp)
        old = work / "baseline"
        old.mkdir()
        archive = work / "baseline.tar"
        with archive.open("wb") as out:
            subprocess.run(
                ["git", "archive", opts.baseline], cwd=ROOT, stdout=out, check=True
            )
        with tarfile.open(archive) as tar:
            tar.extractall(old, filter="data")
        repos = {"baseline": old, "candidate": ROOT}
        sources = {"synthetic": work / "fixture"}
        fixture(sources["synthetic"])
        if opts.real_home:
            sources["real_subset"] = work / "real"
            sources["real_subset"].mkdir()
            real_subset(opts.real_home.expanduser(), sources["real_subset"])
        report = {
            "baseline": opts.baseline,
            "candidate": "working tree",
            "system": platform.system(),
            "architecture": platform.machine(),
            "logical_cpus": os.cpu_count(),
            "python": platform.python_version(),
            "datasets": {},
        }
        for label, source in sources.items():
            files = [p for p in source.rglob("*") if p.is_file()]
            cases = [
                ("cold", ["--json", "--days", "3650", "--limit", "10"]),
                ("warm", ["--json", "--days", "3650", "--limit", "10"]),
                ("incremental", ["--json", "--days", "3650", "--limit", "10"]),
                ("scripts", ["--scripts", "--days", "3650", "--limit", "10"]),
            ]
            cases.append(
                (
                    "date",
                    [
                        "--json",
                        "--days",
                        "3650",
                        "--date",
                        dt.date.today().isoformat(),
                        "--limit",
                        "10",
                    ],
                )
            )
            session = (
                focused_session(source)
                if not opts.case or "focused" in opts.case
                else None
            )
            if session:
                cases.append(
                    (
                        "focused",
                        [
                            "--json",
                            "--days",
                            "3650",
                            "--session",
                            session,
                            "--limit",
                            "10",
                        ],
                    )
                )
            report["datasets"][label] = {
                "files": len(files),
                "bytes": sum(p.stat().st_size for p in files),
                "cases": [
                    run_case(label, source, repos, work, opts.samples, args, mode)
                    for mode, args in cases
                    if not opts.case or mode in opts.case
                ],
            }
        print(json.dumps(report, indent=2))
        return int(
            any(
                not case["substantive_output_equal"]
                for dataset in report["datasets"].values()
                for case in dataset["cases"]
            )
        )


if __name__ == "__main__":
    sys.exit(main())
