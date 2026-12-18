"""Read-only PR monitoring against a stub gh and an isolated installation."""

import json
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LOCAL = ROOT / "chezmoi/dot_local"
NIX = "borland502/nix-config"
SHA = "a" * 40
NEXT = "b" * 40
PR = {
    "number": 12,
    "headRefOid": SHA,
    "state": "OPEN",
    "isDraft": False,
    "mergeStateStatus": "CLEAN",
    "mergeable": "MERGEABLE",
    "reviewDecision": "",
}
VALIDATION = (
    "Flake Check (Ubuntu)",
    "Linux Host Build",
    "WSL System Build",
    "WSL Home Manager Build",
    "Devcontainer Home Build",
    "Darwin Build",
)
ACQUISITION = (
    "The job was not acquired by Runner of type hosted even after multiple attempts"
)
CAPACITY = "Due to capacity constraints, jobs targeting macOS arm64 runners may experience longer queue times."


def check(name="unit", result="success", sha=SHA, job=1, run=10):
    return {
        "name": name,
        "id": job + 100,
        "head_sha": sha,
        "status": "completed" if result else "queued",
        "conclusion": result,
        "details_url": f"https://github.com/{NIX}/actions/runs/{run}/job/{job}",
        "app": {"slug": "github-actions"},
    }


def pages(rows, key, **fields):
    return [{key: rows, "total_count": len(rows), **fields}]


class PRTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name)
        bin_dir = self.home / ".local/bin"
        bin_dir.mkdir(parents=True)
        for name in ("gh-wait-job", "monitor-gh-run"):
            shutil.copy2(LOCAL / "bin" / ("executable_" + name), bin_dir / name)
        shutil.copytree(LOCAL / "lib/agent_tools", self.home / ".local/lib/agent_tools")
        self.monitor = bin_dir / "monitor-gh-run"
        self.trace = self.home / "trace"
        self.env = dict(
            os.environ, HOME=tmp.name, PATH=f"{bin_dir}:{os.environ['PATH']}"
        )
        self.env.pop("AGENT_TOOLS_LIB", None)
        gh = bin_dir / "gh"
        gh.write_text(r"""#!/usr/bin/env python3
import json, sys
from pathlib import Path

argv = sys.argv[1:]
data = json.loads(Path("fixture").read_text())
repo = data["repo"]
trace = Path("trace")
with trace.open("a") as stream:
    stream.write(" ".join(argv) + "\n")
count = trace.read_text().splitlines().count(" ".join(argv))
if count <= data.get("failures", 0) and argv[0] == data.get("command"):
    sys.exit(data["failure"])
if argv[:3] == ["pr", "view", "12"] and argv[argv.index("--repo") + 1] == repo:
    prs = data["views"]
    index = trace.read_text().count("pr view") - 1
    pr = prs[min(index, len(prs) - 1)]
    print(json.dumps({key: pr[key] for key in argv[argv.index("--json") + 1].split(",")}))
elif argv[:3] == ["api", "--method", "GET"]:
    endpoint = argv[-1].split("?")[0]
    assert endpoint.startswith("repos/" + repo + "/")
    assert ("--allow-escape-sequences" in argv) == endpoint.endswith("/logs")
    key = endpoint[len("repos/" + repo + "/"):]
    value = data.get(f"{key}#{count}", data[key])
    if isinstance(value, list):
        assert "--paginate" in argv and "--slurp" in argv
    print(value if isinstance(value, str) else json.dumps(value))
else:
    sys.exit("unexpected gh command")
""")
        gh.chmod(0o755)
        self.fixture = {"views": [PR]}
        self.revision(SHA, [check()])

    def revision(self, sha, checks, statuses=None):
        self.fixture[f"commits/{sha}/check-runs"] = pages(checks, "check_runs")
        self.fixture[f"commits/{sha}/status"] = pages(
            statuses or [], "statuses", sha=sha
        )

    def run_pr(self, *args, repo="owner/project", timeout=0):
        self.trace.write_text("")
        self.fixture["repo"] = repo
        (self.home / "fixture").write_text(json.dumps(self.fixture))
        result = subprocess.run(
            [
                self.monitor,
                "--pr",
                "12",
                "--repo",
                repo,
                "--interval",
                "1",
                "--timeout",
                str(timeout),
                *args,
            ],
            text=True,
            capture_output=True,
            check=False,
            timeout=10,
            env=self.env,
            cwd=self.home,
        )
        self.assertNotIn("Traceback", result.stderr)
        self.assertNotRegex(
            self.trace.read_text(), r"cancel|merge\b|approve\b|POST|PATCH"
        )
        return result

    def test_retries_only_temporary_transport_errors(self):
        for cmd, error in (
            ("pr", "read: connection reset by peer"),
            ("api", "gh: HTTP 503"),
        ):
            self.fixture.update(command=cmd, failure=error, failures=1)
            result = self.run_pr(timeout=8)
            self.assertEqual(result.returncode, 0, result.stderr)
        self.fixture.update(command="pr", failure="gh: HTTP 403")
        self.assertEqual(self.run_pr(timeout=8).returncode, 1)
        self.assertEqual(len(self.trace.read_text().splitlines()), 1)

    def test_retry_limit_and_deadline(self):
        self.fixture.update(command="pr", failure="gh: HTTP 502", failures=99)
        for timeout, code, calls in [(0, 1, 1), (1, 124, 1), (8, 1, 3)]:
            with self.subTest(timeout=timeout):
                self.assertEqual(self.run_pr(timeout=timeout).returncode, code)
                self.assertEqual(len(self.trace.read_text().splitlines()), calls)

    def test_rejects_incompatible_options_before_gh(self):
        for args in (
            ("99",),
            ("--cancel-duplicates",),
            ("--job", "test"),
            ("--wait-for-completion",),
            ("--repo", "a/../b"),
        ):
            with self.subTest(args=args):
                result = self.run_pr(*args)
                self.assertEqual(result.returncode, 64, result.stderr)
                self.assertIn("--pr", result.stderr)
                self.assertEqual(self.trace.read_text(), "")

    def test_generic_success_requires_an_actual_result(self):
        self.revision(SHA, [])
        self.assertEqual(self.run_pr().returncode, 124)
        self.revision(
            SHA,
            [],
            [{"context": "commit status", "state": "success", "target_url": None}],
        )
        result = self.run_pr()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn(SHA, result.stdout)

    def test_remaining_checks_statuses_and_urls_only_print_on_change(self):
        self.revision(
            SHA,
            [check("slow", None)],
            [
                {
                    "context": "external",
                    "state": "pending",
                    "target_url": "https://example.org/job",
                }
            ],
        )
        result = self.run_pr(timeout=2)
        self.assertEqual(result.returncode, 124, result.stderr)
        self.assertGreaterEqual(self.trace.read_text().count("/check-runs"), 2)
        for text in (
            "slow",
            "external",
            "https://example.org/job",
            check()["details_url"],
        ):
            self.assertEqual(result.stdout.count(text), 1, result.stdout)

    def test_terminal_failure_and_branch_protection(self):
        self.revision(SHA, [check(), check("extra", "skipped", job=2)])
        self.assertEqual(self.run_pr().returncode, 1)
        self.revision(
            SHA,
            [check()],
            [{"context": "external", "state": "failure", "target_url": None}],
        )
        self.assertEqual(self.run_pr().returncode, 1)
        self.revision(SHA, [check()])
        for change in (
            {"mergeStateStatus": "BLOCKED"},
            {"mergeable": "CONFLICTING"},
            {"mergeStateStatus": "UNSTABLE"},
            {"reviewDecision": "REVIEW_REQUIRED"},
            {"reviewDecision": "CHANGES_REQUESTED"},
            {"isDraft": True},
            {"state": "CLOSED"},
        ):
            with self.subTest(change=change):
                self.fixture["views"] = [{**PR, **change}]
                self.assertEqual(self.run_pr().returncode, 1)

    def test_ignores_old_success_or_failure_after_push(self):
        for old, new, code in (("success", "failure", 1), ("failure", "success", 0)):
            with self.subTest(old=old):
                self.fixture["views"] = [PR, {**PR, "headRefOid": NEXT}]
                self.revision(SHA, [check(result=old)])
                self.revision(NEXT, [check(sha=NEXT, result=new)])
                result = self.run_pr(timeout=5)
                self.assertEqual(result.returncode, code, result.stderr)
                self.assertIn(NEXT, result.stdout)
                self.assertIn(f"commits/{NEXT}/check-runs", self.trace.read_text())

    def test_refuses_stale_truncated_and_malformed_data(self):
        for endpoint, bad in (
            ("check-runs", pages([check(sha=NEXT)], "check_runs")),
            ("check-runs", pages([check()], "check_runs", total_count=2)),
            ("check-runs", pages([dict(check(), status="queued")], "check_runs")),
            ("check-runs", "not json"),
            ("status", pages([], "statuses", sha=NEXT)),
            ("status", []),
        ):
            with self.subTest(endpoint=endpoint, bad=bad):
                self.revision(SHA, [check()])
                self.fixture[f"commits/{SHA}/{endpoint}"] = bad
                self.assertEqual(self.run_pr().returncode, 1)

    def nix(self, worker="cancelled"):
        checks = [check(name, job=i) for i, name in enumerate(VALIDATION, 1)]
        checks += [
            check("Gitleaks", job=7, run=11),
            check("Darwin runner", worker, job=8, run=12),
        ]
        self.revision(SHA, checks)
        self.fixture["views"] = [
            dict(PR, mergeStateStatus="UNSTABLE" if worker == "cancelled" else "CLEAN")
        ]
        for run_id, name, filename in (
            (10, "Nix Validation", "nix-validation"),
            (11, "Secrets Scan", "secrets-scan"),
            (12, "Darwin worker", "darwin-worker"),
        ):
            run = {
                "name": name,
                "id": run_id,
                "run_attempt": 2,
                "head_sha": SHA,
                "path": f".github/workflows/{filename}.yml",
                "event": "pull_request",
                "status": "completed",
                "conclusion": "failure"
                if run_id == 12 and worker == "cancelled"
                else "success",
                "display_title": f"Darwin pull_request refs/pull/12/merge {NEXT} synchronize 2026-11-14T17:02:30Z",
            }
            self.fixture[f"actions/runs/{run_id}"] = run
            jobs = []
            for row in checks:
                if f"/runs/{run_id}/" not in row["details_url"]:
                    continue
                job = {
                    "name": row["name"],
                    "id": row["id"] - 100,
                    "head_sha": SHA,
                    "run_id": run_id,
                    "run_attempt": 2,
                    "status": "completed",
                    "conclusion": row["conclusion"],
                    "steps": [],
                    "runner_id": 0,
                    "labels": ["macos-15"],
                    "runner_name": "",
                    "check_run_url": f"https://api.github.com/repos/{NIX}/check-runs/{row['id']}",
                }
                jobs.append(job)
                self.fixture[f"actions/jobs/{job['id']}"] = job
            self.fixture[f"actions/runs/{run_id}/attempts/2/jobs"] = pages(jobs, "jobs")
        self.fixture["actions/jobs/6/logs"] = (
            "\x1b[32mWorker validation\x1b[0m\n"
            "2026-11-14T17:02:30.1234567Z Darwin build was not run: GitHub reported macOS "
            "runner acquisition failure and capacity constraints. "
            f"[Darwin runner job]({checks[-1]['details_url']})\n"
        )
        self.fixture["check-runs/108/annotations"] = [
            [
                {
                    "path": ".github",
                    "title": "",
                    "annotation_level": level,
                    "message": message,
                }
            ]
            for level, message in (("failure", ACQUISITION), ("notice", CAPACITY))
        ]
        return checks

    def test_duplicate_results_do_not_hide_missing_pages(self):
        self.revision(SHA, [check(), check()])
        self.assertEqual(self.run_pr().returncode, 1)
        self.revision(SHA, [], [{"context": "test", "state": "success"}] * 2)
        self.assertEqual(self.run_pr().returncode, 1)

    def test_waits_for_matching_workflows_even_when_all_checks_succeeded(self):
        for key, status in (
            ("actions/runs/10#1", "in_progress"),
            ("actions/runs/12#2", "queued"),
        ):
            with self.subTest(key=key):
                self.fixture = {}
                self.nix("success")
                run = self.fixture[key.split("#")[0]]
                self.fixture[key] = dict(run, status=status, conclusion=None)
                result = self.run_pr(repo=NIX, timeout=8)
                self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
                self.assertIn(status, result.stdout)
                self.assertEqual(self.trace.read_text().count("/check-runs"), 2)

    def test_rejects_inconsistent_pending_workflow_evidence(self):
        for change in (
            {"head_sha": NEXT},
            {"display_title": "other PR"},
            {"status": "unknown"},
            {"conclusion": "success"},
        ):
            with self.subTest(change=change):
                self.nix("success")
                run = self.fixture["actions/runs/12"]
                run.update(status="queued", conclusion=None)
                run.update(change)
                self.assertEqual(self.run_pr(repo=NIX).returncode, 1)

    def test_partial_rerun_retains_earlier_successes_on_the_same_revision(self):
        self.nix()
        # Only Darwin Build was re-run on the second validation attempt.
        page = self.fixture["actions/runs/10/attempts/2/jobs"][0]
        for job in page["jobs"][:-1]:
            job["run_attempt"] = 1
        page.update(jobs=page["jobs"][-1:], total_count=1)
        result = self.run_pr(repo=NIX, timeout=6)
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_cannot_waive_an_invalid_runner_id(self):
        self.nix()
        self.fixture["actions/jobs/8"]["runner_id"] = False
        self.assertEqual(self.run_pr(repo=NIX, timeout=6).returncode, 1)

    def test_nix_requires_all_workflows_only_in_the_nix_repository(self):
        self.revision(SHA, [check("Darwin Build")])
        result = self.run_pr(repo=NIX)
        self.assertEqual(result.returncode, 124, result.stderr)
        self.assertIn("Gitleaks", result.stdout)
        self.assertEqual(self.run_pr().returncode, 0)
        self.nix("success")
        result = self.run_pr(repo=NIX, timeout=6)
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_dynamic_worker_run_name_matches_only_its_verified_title(self):
        for outcome in ("success", "cancelled"):
            with self.subTest(outcome=outcome):
                self.nix(outcome)
                run = self.fixture["actions/runs/12"]
                run["name"] = run["display_title"]
                result = self.run_pr(repo=NIX, timeout=8)
                self.assertEqual(result.returncode, 0, result.stdout)
        run["name"] = "other workflow"
        self.assertEqual(self.run_pr(repo=NIX, timeout=8).returncode, 1)

    def test_only_matching_nix_capacity_waiver_passes(self):
        self.nix()
        result = self.run_pr(repo=NIX, timeout=6)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("did not run", result.stdout)
        self.assertIn("/check-runs/108/annotations", self.trace.read_text())
        self.assertIn("/actions/jobs/8", self.trace.read_text())
        self.assertEqual(self.run_pr().returncode, 1)
        self.fixture["views"] = [dict(PR, mergeStateStatus="BLOCKED")]
        self.assertEqual(self.run_pr(repo=NIX).returncode, 1)

    def test_decorated_summary_does_not_establish_a_waiver(self):
        self.nix()
        key = "actions/jobs/6/logs"
        self.fixture[key] = self.fixture[key].replace(
            "Darwin build", "\x1b[31mDarwin build"
        )
        result = self.run_pr(repo=NIX, timeout=8)
        self.assertEqual(result.returncode, 1)
        self.assertNotIn("\x1b", result.stdout + result.stderr)

    def test_rejects_conflicting_or_missing_darwin_evidence(self):
        for field, updates in (
            ("actions/jobs/8", {"runner_id": 42}),
            ("actions/jobs/8", {"run_attempt": 1}),
            (
                "actions/jobs/8",
                {"check_run_url": f"https://api.github.com/repos/{NIX}/check-runs/10"},
            ),
            ("actions/runs/12", {"event": "push"}),
            ("actions/runs/12", {"head_sha": NEXT}),
            ("actions/runs/12", {"display_title": "other PR"}),
            ("actions/runs/10", {"path": ".github/workflows/other.yml"}),
            ("actions/jobs/6/logs", "wrong runner job"),
            (
                "check-runs/108/annotations",
                [
                    [
                        {
                            "path": ".github",
                            "title": "",
                            "annotation_level": "notice",
                            "message": CAPACITY,
                        }
                    ]
                ],
            ),
        ):
            with self.subTest(field=field, updates=updates):
                self.nix()
                if isinstance(updates, dict):
                    self.fixture[field].update(updates)
                else:
                    self.fixture[field] = updates
                result = self.run_pr(repo=NIX, timeout=6)
                self.assertEqual(result.returncode, 1, result.stderr)

    def test_push_discards_an_old_gate_error(self):
        self.nix()
        self.fixture["actions/jobs/6/logs"] = "an obsolete gate"
        self.fixture["views"].append({**PR, "headRefOid": NEXT})
        self.revision(NEXT, [check("Gitleaks", "failure", sha=NEXT)])
        result = self.run_pr(repo=NIX, timeout=6)
        self.assertEqual(result.returncode, 1)
        self.assertIn(NEXT, result.stdout)
        self.assertIn("Gitleaks: failure", result.stdout)

    def test_conflicting_worker_job_evidence_names_the_job(self):
        checks = self.nix()
        job = self.fixture["actions/jobs/8"]
        self.fixture["actions/jobs/8"] = job.copy()
        job["steps"] = [{"name": "Build"}]
        result = self.run_pr(repo=NIX, timeout=6)
        self.assertEqual(result.returncode, 1)
        self.assertIn(checks[-1]["details_url"], result.stdout + result.stderr)

    def test_worker_cancellation_waits_for_gate_but_real_build_failure_does_not(self):
        checks = self.nix()
        checks[5].update(status="queued", conclusion=None)
        self.assertEqual(self.run_pr(repo=NIX).returncode, 124)
        checks[-1]["conclusion"] = "failure"
        self.assertEqual(self.run_pr(repo=NIX).returncode, 1)
