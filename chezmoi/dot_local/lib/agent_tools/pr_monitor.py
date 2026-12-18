"""Read-only, revision-specific pull request monitoring."""

import re
import sys
import time

from . import darwin_gate as gate
from .process import ProcessError, ProcessTimeout, run, run_json

NIX = "borland502/nix-config"
VALIDATION = (
    "Flake Check (Ubuntu)",
    "Linux Host Build",
    "WSL System Build",
    "WSL Home Manager Build",
    "Devcontainer Home Build",
    "Darwin Build",
)
WORKFLOWS = {
    "Nix Validation": (".github/workflows/nix-validation.yml", VALIDATION),
    "Secrets Scan": (".github/workflows/secrets-scan.yml", ("Gitleaks",)),
    "Darwin worker": (gate.WORKFLOW, (gate.JOB,)),
}
EXPECTED = {name for _, names in WORKFLOWS.values() for name in names}
PENDING = {"queued", "in_progress", "waiting", "requested", "pending"}
FIELDS = "number,headRefOid,state,isDraft,mergeStateStatus,mergeable,reviewDecision"


class GitHub:
    def __init__(self, repo, number, timeout):
        self.repo = repo
        self.number = number
        self.deadline = time.monotonic() + timeout
        self.once = timeout == 0

    def budget(self):
        if self.once:
            return 1
        remaining = self.deadline - time.monotonic()
        if remaining <= 0:
            raise ProcessTimeout("PR deadline expired")
        return min(60, remaining)

    def _read(self, args, *, log=False):
        """Retry a short outage without extending the PR deadline."""
        for attempt in range(3):
            try:
                if log:
                    return run(args, timeout=self.budget()).stdout
                return run_json(args, timeout=self.budget())
            except ProcessTimeout:
                raise
            except ProcessError as error:
                temporary = re.search(
                    r"connection reset by peer|TLS handshake timeout|HTTP 50[234]\b",
                    str(error),
                    re.IGNORECASE,
                )
                if self.once or attempt == 2 or not temporary:
                    raise
                time.sleep(min(2**attempt, self.budget()))

    def view(self):
        pr = self._read(
            [
                "gh",
                "pr",
                "view",
                str(self.number),
                "--repo",
                self.repo,
                "--json",
                FIELDS,
            ],
        )
        if (
            not isinstance(pr, dict)
            or pr["number"] != self.number
            or not re.fullmatch("[0-9a-f]{40}", pr["headRefOid"])
        ):
            raise ValueError("invalid PR revision")
        return pr

    def api(self, endpoint, *, pages=False, log=False):
        args = ["gh", "api", "--method", "GET"]
        if pages:
            args += ["--paginate", "--slurp"]
        if log:
            # Actions logs can contain ANSI colors. Capture privately and match
            # only the exact summary line. Never print the downloaded log.
            args.append("--allow-escape-sequences")
        args.append(f"repos/{self.repo}/{endpoint}")
        result = self._read(args, log=log)
        if log:
            return result
        if not isinstance(result, list if pages else dict):
            raise TypeError("invalid response from GitHub")
        return result

    def rows(self, endpoint, field=None, *, sha=None):
        pages = self.api(endpoint + "?per_page=100", pages=True)
        if not pages:
            raise ValueError("missing GitHub result pages")
        rows = []
        for page in pages:
            if field:
                if (
                    not isinstance(page, dict)
                    or type(page["total_count"]) is not int
                    or page["total_count"] != pages[0]["total_count"]
                    or (sha and page["sha"] != sha)
                ):
                    raise ValueError("inconsistent GitHub results")
                page = page[field]
            if not isinstance(page, list) or not all(
                isinstance(row, dict) for row in page
            ):
                raise ValueError("invalid GitHub results")
            rows.extend(page)
        if field and len(rows) != pages[0]["total_count"]:
            raise ValueError("incomplete GitHub results")
        return rows


def job_ids(check):
    match = re.fullmatch(
        rf"https://github\.com/{re.escape(NIX)}/actions/runs/([1-9]\d*)/job/([1-9]\d*)",
        check["details_url"],
    )
    if not match or check["app"]["slug"] != "github-actions":
        raise ValueError("unrecognized Nix workflow job")
    return tuple(map(int, match.groups()))


class WorkflowPending(Exception):
    """The workflow is still running despite terminal check runs."""


def workflow_record(api, sha, workflow, run_id, previous=None):
    path, _ = WORKFLOWS[workflow]
    record = api.api(f"actions/runs/{run_id}")
    # The worker can use its verified PR event title as its workflow name.
    names_allowed = {workflow}
    if path == gate.WORKFLOW:
        names_allowed.add(record["display_title"])
    attempt = record["run_attempt"]
    if (
        record["id"] != run_id
        or record["name"] not in names_allowed
        or record["path"] != path
        or record["head_sha"] != sha
        or record["event"] != "pull_request"
        or type(attempt) is not int
        or attempt < 1
    ):
        raise ValueError(f"{workflow} does not match the PR workflow")
    if path == gate.WORKFLOW and not re.fullmatch(
        rf"Darwin pull_request refs/pull/{api.number}/merge [0-9a-f]{{40}} "
        r"(?:opened|reopened|synchronize) \d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ",
        record["display_title"],
    ):
        raise ValueError("Darwin worker does not match this PR event")
    if previous and (
        record["display_title"] != previous["display_title"]
        or attempt < previous["run_attempt"]
    ):
        raise ValueError("Darwin worker title changed or attempt regressed")
    status = record["status"]
    if status in PENDING and record["conclusion"] is None:
        raise WorkflowPending(f"{workflow}: {status}")
    if status != "completed" or (
        path != gate.WORKFLOW and record["conclusion"] != "success"
    ):
        raise ValueError(f"{workflow} does not match the completed PR workflow")
    return record


def verify_workflow(api, sha, checks, workflow):
    """Bind all expected checks to jobs in one PR workflow on this revision."""
    _, names = WORKFLOWS[workflow]
    run_id, _ = job_ids(checks[names[0]])
    record = workflow_record(api, sha, workflow, run_id)
    attempt = record["run_attempt"]
    jobs = api.rows(f"actions/runs/{run_id}/attempts/{attempt}/jobs", "jobs")
    by_name = {job["name"]: job for job in jobs}
    if not jobs or len(by_name) != len(jobs) or not by_name.keys() <= set(names):
        raise ValueError(f"unexpected job set for {workflow}")
    for name in names:
        check = checks[name]
        check_run, job_id = job_ids(check)
        job = by_name.get(name)
        if job is None:
            # A partial rerun keeps successful checks from previous attempts.
            if attempt == 1:
                raise ValueError(f"missing job for {name}")
            job = api.api(f"actions/jobs/{job_id}")
            if not 0 < job["run_attempt"] < attempt:
                raise ValueError(f"invalid previous attempt for {name}")
        elif job["run_attempt"] != attempt:
            raise ValueError(f"inconsistent attempt for {name}")
        if (
            check_run != run_id
            or job["id"] != job_id
            or job["run_id"] != run_id
            or job["name"] != name
            or job["head_sha"] != sha
            or job["status"] != "completed"
            or job["conclusion"] != check["conclusion"]
            or gate.check_run_id(job, NIX) != check["id"]
        ):
            raise ValueError(f"{workflow} job does not match its check")
    return record, by_name


def verify_nix(api, sha, checks):
    records = {name: verify_workflow(api, sha, checks, name) for name in WORKFLOWS}
    worker, jobs = records["Darwin worker"]

    raw = checks[gate.JOB]
    run_id, job_id = job_ids(raw)
    attempt = worker["run_attempt"]
    title = worker["display_title"]
    job = api.api(f"actions/jobs/{job_id}")
    check_id = gate.check_run_id(job, NIX)
    if (
        job["id"] != job_id
        or check_id != raw["id"]
        or job["conclusion"] != raw["conclusion"]
    ):
        raise ValueError("Darwin worker job changed")
    notes = []
    if raw["conclusion"] == "cancelled":
        # The validation job prints its summary, including the exact worker job URL.
        _, validation_id = job_ids(checks["Darwin Build"])
        log = api.api(f"actions/jobs/{validation_id}/logs", log=True)
        links = [line for line in log.splitlines() if "[Darwin runner job]" in line]
        expected = gate.summary_line("waived", raw["details_url"])
        if len(links) != 1 or not re.fullmatch(
            r"(?:[\d.T:Z-]+ )?" + re.escape(expected), links[0]
        ):
            raise ValueError(
                "missing or ambiguous Darwin Build summary for the cancelled job"
            )
        notes = api.rows(f"check-runs/{check_id}/annotations")
    # Both the pinned attempt and the individual job must support the decision.
    for evidence in (jobs[gate.JOB], job):
        result = gate.decision(
            worker, evidence, notes, run_id=run_id, attempt=attempt, sha=sha
        )
    current = workflow_record(api, sha, "Darwin worker", run_id, worker)
    gate.identity(current, run_id, attempt, sha, "pull_request", title)
    if current["conclusion"] != worker["conclusion"]:
        raise ValueError("Darwin worker conclusion changed")
    return result == "waived"


def results(api, sha):
    """Return a verdict and only outstanding or exceptional checks."""
    checks = api.rows(f"commits/{sha}/check-runs", "check_runs")
    statuses = api.rows(f"commits/{sha}/status", "statuses", sha=sha)
    if len({row["id"] for row in checks}) != len(checks) or len(
        {row["context"] for row in statuses}
    ) != len(statuses):
        raise ValueError("duplicate GitHub results")
    remaining = []
    failed = False
    nix = {}
    for row in checks:
        name, state, conclusion = row["name"], row["status"], row["conclusion"]
        if (
            row["head_sha"] != sha
            or not isinstance(name, str)
            or not name.strip()
            or type(row["id"]) is not int
            or row["id"] <= 0
            or (state == "completed" and not conclusion)
            or (
                state != "completed"
                and (state not in PENDING or conclusion is not None)
            )
        ):
            raise ValueError("stale or invalid check run")
        if api.repo == NIX and name in EXPECTED:
            if name in nix:
                raise ValueError(f"ambiguous check {name}")
            nix[name] = row
            if name == gate.JOB and conclusion == "cancelled":
                continue
        if conclusion != "success":
            failed |= state == "completed"
            remaining.append(
                f"{name}: {conclusion or state} {row.get('details_url') or ''}"
            )
    for row in statuses:
        name, state = row["context"], row["state"]
        if (
            not isinstance(name, str)
            or not name.strip()
            or state not in {"pending", "success", "failure", "error"}
        ):
            raise ValueError("invalid commit status")
        if state != "success":
            failed |= state != "pending"
            remaining.append(f"{name}: {state} {row.get('target_url') or ''}")
    if api.repo == NIX:
        remaining.extend(f"{name}: missing" for name in sorted(EXPECTED - nix.keys()))
    elif not (checks or statuses):
        remaining.append("no checks reported")
    if remaining:
        worker = nix.get(gate.JOB)
        if worker and worker["conclusion"] == "cancelled":
            remaining.append(
                f"{gate.JOB}: cancelled, unverified {worker['details_url']}"
            )
        return ("failed" if failed else "pending"), sorted(remaining)
    if nix:
        url = nix[gate.JOB]["details_url"]
        try:
            if verify_nix(api, sha, nix):
                return "waived", [f"macOS build did not run (capacity): {url}"]
        except WorkflowPending as pending:
            return "pending", [str(pending)]
        except (gate.GateError, ValueError) as error:
            return "failed", [str(error), f"{gate.JOB}: {url}"]
    return "success", []


def verdict(pr, state):
    if pr["state"] != "OPEN" or pr["isDraft"] is not False:
        return 1, "PR is closed or a draft"
    if state == "failed":
        return 1, state
    merge, review = pr["mergeStateStatus"], pr["reviewDecision"]
    if state == "pending":
        return None, state
    if merge == "UNKNOWN" or pr["mergeable"] == "UNKNOWN":
        return None, "waiting for mergeability"
    if (
        pr["mergeable"] != "MERGEABLE"
        or review not in ("", "APPROVED")
        or not (merge == "CLEAN" or (merge == "UNSTABLE" and state == "waived"))
    ):
        return 1, f"blocked ({merge}, {pr['mergeable']}, {review or 'no decision'})"
    return 0, "checks passed"


def wait_for_pr(repo, number, interval, timeout):
    api = GitHub(repo.lower(), number, timeout)
    previous = None
    try:
        pr = api.view()
        while True:
            sha = pr["headRefOid"]
            try:
                state, lines = results(api, sha)
            except ProcessTimeout:
                raise
            except (KeyError, TypeError, ValueError, ProcessError) as error:
                # A push may invalidate a read while evidence is being collected.
                state, lines = "failed", [f"cannot verify checks: {error}"]
            pr = api.view()
            if pr["headRefOid"] != sha:
                print(
                    f"PR #{number} head changed to {pr['headRefOid']}, discarding {sha}",
                    flush=True,
                )
                if time.monotonic() >= api.deadline:
                    break
                continue
            code, summary = verdict(pr, state)
            report = "\n  ".join(
                [
                    f"PR #{number} {sha}: {summary} https://github.com/{api.repo}/pull/{number}",
                    *lines,
                ]
            )
            if report != previous:
                print(report, flush=True)
                previous = report
            if code is not None:
                return code
            remaining = api.deadline - time.monotonic()
            if remaining <= 0:
                break
            time.sleep(min(interval, remaining))
            pr = api.view()
    except ProcessTimeout:
        pass
    except (KeyError, TypeError, ValueError, ProcessError) as error:
        print(f"PR #{number}: {error}", file=sys.stderr)
        return 1
    print(f"Timed out waiting for PR #{number}", file=sys.stderr)
    return 124
