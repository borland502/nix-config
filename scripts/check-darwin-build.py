#!/usr/bin/env python3
"""Gate a revision on its matching Darwin worker, with a narrow capacity waiver."""

import json
import os
import re
import subprocess
import sys
import time
from pathlib import Path
from urllib.parse import urlencode

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "chezmoi/dot_local/lib"))
from agent_tools.darwin_gate import (
    ACQUISITION,
    CAPACITY,
    JOB,
    WORKFLOW,
    GateError,
    check_run_id,
    decision,
    identity,
    matches,
    summary_line,
)

__all__ = [
    "ACQUISITION",
    "CAPACITY",
    "JOB",
    "WORKFLOW",
    "GateError",
    "api",
    "check_run_id",
    "decision",
    "gate",
    "identity",
    "main",
    "matches",
    "pages",
    "runs",
    "wait_once",
]

DISCOVERY_SECONDS = 180
RUN_SECONDS = 120 * 60
POLL_SECONDS = 15


def api(path, *, paginate=False):
    args = ["gh", "api", "--method", "GET"]
    if paginate:
        args += ["--paginate", "--slurp"]
    try:
        result = subprocess.run(
            args + [path], capture_output=True, text=True, check=True, timeout=60
        )
        return json.loads(result.stdout)
    except (OSError, subprocess.SubprocessError, ValueError) as exc:
        raise GateError("GitHub API request failed") from exc


def pages(path, field=None):
    result = api(path, paginate=True)
    if not isinstance(result, list):
        raise GateError("invalid API pagination response")
    rows = []
    for page in result:
        if field is not None:
            if (
                not isinstance(page, dict)
                or type(page.get("total_count")) is not int
                or page["total_count"] > 1000
            ):
                raise GateError("invalid or truncated API results")
            page = page.get(field)
        if not isinstance(page, list) or not all(isinstance(row, dict) for row in page):
            raise GateError("invalid API results")
        rows.extend(page)
    return rows


def runs(repo, sha, event, title):
    query = urlencode({"head_sha": sha, "event": event, "per_page": 100})
    return [
        run
        for run in pages(f"repos/{repo}/actions/runs?{query}", "workflow_runs")
        if matches(run, sha, event, title)
    ]


def wait_once(deadline):
    remaining = deadline - time.monotonic()
    if remaining <= 0:
        raise GateError("timed out waiting for Darwin worker")
    time.sleep(min(POLL_SECONDS, remaining))


def gate(repo, sha, event, title):
    deadline = time.monotonic() + DISCOVERY_SECONDS
    while True:
        found = runs(repo, sha, event, title)
        if len(found) > 1:
            raise GateError("ambiguous matching Darwin workers")
        if found:
            break
        wait_once(deadline)
    run = found[0]
    run_id, attempt = run.get("id"), run.get("run_attempt")
    if (
        type(run_id) is not int
        or run_id <= 0
        or type(attempt) is not int
        or attempt <= 0
    ):
        raise GateError("missing worker run identity")
    deadline = time.monotonic() + RUN_SECONDS
    while True:
        run = api(f"repos/{repo}/actions/runs/{run_id}")
        identity(run, run_id, attempt, sha, event, title)
        if run.get("status") == "completed":
            break
        if run.get("status") not in (
            "queued",
            "in_progress",
            "waiting",
            "requested",
            "pending",
        ):
            raise GateError("invalid worker status")
        wait_once(deadline)
    found = runs(repo, sha, event, title)
    if len(found) != 1:
        raise GateError("ambiguous or missing matching Darwin worker")
    identity(found[0], run_id, attempt, sha, event, title)
    jobs = pages(
        f"repos/{repo}/actions/runs/{run_id}/attempts/{attempt}/jobs?per_page=100",
        "jobs",
    )
    if len(jobs) != 1:
        raise GateError("unexpected worker jobs")
    job = jobs[0]
    if type(job.get("id")) is not int or job["id"] <= 0:
        raise GateError("missing worker job identity")
    try:
        annotations = []
        if run.get("conclusion") != "success" or job.get("conclusion") != "success":
            check_id = check_run_id(job, repo)
            annotations = pages(
                f"repos/{repo}/check-runs/{check_id}/annotations?per_page=100"
            )
        result = decision(
            run, job, annotations, run_id=run_id, attempt=attempt, sha=sha
        )
        identity(
            api(f"repos/{repo}/actions/runs/{run_id}"),
            run_id,
            attempt,
            sha,
            event,
            title,
        )
    except GateError as exc:
        url = f"https://github.com/{repo}/actions/runs/{run_id}/job/{job['id']}"
        raise GateError(f"{exc}; worker job: {url}") from exc
    return result, run_id, attempt, job["id"]


def main():
    repo = os.environ.get("GITHUB_REPOSITORY", "")
    sha = os.environ.get("WORKER_HEAD_SHA", "")
    event = os.environ.get("GITHUB_EVENT_NAME", "")
    title = os.environ.get("WORKER_RUN_NAME", "")
    if (
        not re.fullmatch(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", repo)
        or not re.fullmatch(r"[0-9a-fA-F]{40}", sha)
        or event not in ("push", "pull_request")
        or not title
    ):
        raise GateError("missing or invalid gate configuration")
    result, run_id, _attempt, job_id = gate(repo, sha, event, title)
    url = f"https://github.com/{repo}/actions/runs/{run_id}/job/{job_id}"
    summary = summary_line(result, url) + "\n"
    print(summary, end="")
    if os.environ.get("GITHUB_STEP_SUMMARY"):
        with Path(os.environ["GITHUB_STEP_SUMMARY"]).open(
            "a", encoding="utf-8"
        ) as stream:
            stream.write(summary)


if __name__ == "__main__":
    try:
        main()
    except (GateError, OSError) as exc:
        print(f"Darwin gate: {exc}", file=sys.stderr)
        sys.exit(1)
