#!/usr/bin/env python3
"""Gate a revision on its matching Darwin worker, with a narrow capacity waiver."""

import json
import os
import re
import subprocess
import sys
import time
from pathlib import Path
from urllib.parse import urlencode, urlsplit

WORKFLOW = ".github/workflows/darwin-worker.yml"
JOB = "Darwin runner"
ACQUISITION = (
    "The job was not acquired by Runner of type hosted even after multiple attempts"
)
CAPACITY = "Due to capacity constraints, jobs targeting macOS arm64 runners may experience longer queue times."
DISCOVERY_SECONDS = 180
RUN_SECONDS = 120 * 60
POLL_SECONDS = 15


class GateError(Exception):
    pass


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


def matches(run, sha, event, title):
    return (
        run.get("path") == WORKFLOW
        and run.get("event") == event
        and run.get("head_sha") == sha
        and run.get("display_title") == title
    )


def runs(repo, sha, event, title):
    query = urlencode({"head_sha": sha, "event": event, "per_page": 100})
    return [
        run
        for run in pages(f"repos/{repo}/actions/runs?{query}", "workflow_runs")
        if matches(run, sha, event, title)
    ]


def identity(run, run_id, attempt, sha, event, title):
    if (
        not isinstance(run, dict)
        or run.get("id") != run_id
        or run.get("run_attempt") != attempt
        or not matches(run, sha, event, title)
    ):
        raise GateError("worker identity or attempt changed")


def decision(run, job, annotations, *, run_id, attempt, sha):
    """Evaluate a pinned, completed run and its job; usable for historical replay."""
    if (
        run.get("status") != "completed"
        or job.get("status") != "completed"
        or job.get("name") != JOB
        or job.get("run_id") != run_id
        or job.get("run_attempt") != attempt
        or job.get("head_sha") != sha
    ):
        raise GateError("worker job metadata does not match the pinned run")
    if run.get("conclusion") == "success" and job.get("conclusion") == "success":
        return "success"
    if (
        run.get("conclusion") not in ("failure", "cancelled")
        or job.get("conclusion") != "cancelled"
        or job.get("steps") != []
        or job.get("labels") != ["macos-15"]
        or job.get("runner_id") != 0
        or job.get("runner_name") != ""
    ):
        raise GateError("Darwin worker did not succeed")
    if not isinstance(annotations, list) or any(
        not isinstance(a, dict)
        or not isinstance(a.get("annotation_level"), str)
        or not isinstance(a.get("message"), str)
        or not isinstance(a.get("title"), str)
        or not isinstance(a.get("path"), str)
        for a in annotations
    ):
        raise GateError("runner acquisition waiver lacks exact evidence")
    failures = [a for a in annotations if a["annotation_level"] == "failure"]
    notices = [a for a in annotations if a["annotation_level"] == "notice"]
    exact = lambda a, message: (
        a["path"] == ".github" and a["title"] == "" and a["message"] == message
    )
    competing = re.compile(
        r"\b(?:cancel(?:l?ing|l?ed|lation)?|supersed(?:ed|ing)|fail(?:ed|ure)?|error|timed?\s*out)\b",
        re.IGNORECASE,
    )
    if (
        len(failures) != 1
        or not exact(failures[0], ACQUISITION)
        or len(failures) + len(notices) != len(annotations)
        or not any(exact(a, CAPACITY) for a in notices)
        or any(competing.search(a["title"] + " " + a["message"]) for a in notices)
    ):
        raise GateError("runner acquisition waiver lacks exact evidence")
    return "waived"


def check_run_id(job, repo):
    url = job.get("check_run_url")
    if not isinstance(url, str):
        raise GateError("missing job check run")
    parts = urlsplit(url)
    match = re.fullmatch(
        rf"/repos/{re.escape(repo)}/check-runs/([1-9][0-9]*)", parts.path
    )
    if (
        parts.scheme != "https"
        or parts.netloc != "api.github.com"
        or parts.query
        or parts.fragment
        or not match
    ):
        raise GateError("invalid job check run")
    return int(match.group(1))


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
    message = (
        "Darwin build succeeded."
        if result == "success"
        else "Darwin build was not run: GitHub reported macOS runner acquisition failure and capacity constraints."
    )
    summary = f"{message} [Darwin runner job]({url})\n"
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
