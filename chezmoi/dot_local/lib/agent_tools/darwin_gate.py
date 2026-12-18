"""Shared evidence checks for CI and the installed PR monitor."""

import re
from urllib.parse import urlsplit

WORKFLOW = ".github/workflows/darwin-worker.yml"
JOB = "Darwin runner"
ACQUISITION = (
    "The job was not acquired by Runner of type hosted even after multiple attempts"
)
CAPACITY = "Due to capacity constraints, jobs targeting macOS arm64 runners may experience longer queue times."


class GateError(Exception):
    pass


def matches(run, sha, event, title):
    return (
        run.get("path") == WORKFLOW
        and run.get("event") == event
        and run.get("head_sha") == sha
        and run.get("display_title") == title
    )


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
        or type(job.get("runner_id")) is not int
        or job["runner_id"] != 0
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

    def exact(a, message):
        return a["path"] == ".github" and a["title"] == "" and a["message"] == message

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


def summary_line(result, url):
    message = (
        "Darwin build succeeded."
        if result == "success"
        else "Darwin build was not run: GitHub reported macOS runner acquisition failure and capacity constraints."
    )
    return f"{message} [Darwin runner job]({url})"
