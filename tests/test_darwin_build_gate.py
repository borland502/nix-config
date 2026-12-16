"""Tests for immutable Darwin worker gating."""

import importlib.util
import subprocess
import sys
import unittest
from pathlib import Path
from unittest import mock

SCRIPT = Path(__file__).resolve().parents[1] / "scripts/check-darwin-build.py"
spec = importlib.util.spec_from_file_location("darwin_gate", SCRIPT)
gate = importlib.util.module_from_spec(spec)
spec.loader.exec_module(gate)

SHA = "a" * 40
REPO = "owner/repo"
TITLE = "darwin unique worker"


def run_record(**overrides):
    return {
        "id": 100,
        "run_attempt": 2,
        "path": gate.WORKFLOW,
        "head_sha": SHA,
        "event": "pull_request",
        "display_title": TITLE,
        "status": "completed",
        "conclusion": "failure",
        **overrides,
    }


def job_record(**overrides):
    return {
        "id": 200,
        "name": gate.JOB,
        "status": "completed",
        "conclusion": "cancelled",
        "run_id": 100,
        "run_attempt": 2,
        "head_sha": SHA,
        "runner_id": 0,
        "runner_name": "",
        "labels": ["macos-15"],
        "steps": [],
        "check_run_url": "https://api.github.com/repos/owner/repo/check-runs/200",
        **overrides,
    }


def annotations():
    return [
        {"path": ".github", "title": "", "annotation_level": level, "message": message}
        for level, message in (("failure", gate.ACQUISITION), ("notice", gate.CAPACITY))
    ]


class DarwinGateTests(unittest.TestCase):
    def test_missing_configuration_fails_cleanly(self):
        result = subprocess.run(
            [sys.executable, str(SCRIPT)],
            env={},
            text=True,
            capture_output=True,
            check=False,
        )
        self.assertEqual(result.returncode, 1)
        self.assertIn("configuration", result.stderr.lower())
        self.assertNotIn("Traceback", result.stderr)

    def test_success_and_precise_acquisition_waiver(self):
        args = {"run_id": 100, "attempt": 2, "sha": SHA}
        self.assertEqual(
            gate.decision(
                run_record(conclusion="success"),
                job_record(conclusion="success"),
                [],
                **args,
            ),
            "success",
        )
        self.assertEqual(
            gate.decision(run_record(), job_record(), annotations(), **args), "waived"
        )
        benign = {
            "path": ".github",
            "title": "Info",
            "annotation_level": "notice",
            "message": "A runner pool update is scheduled.",
        }
        self.assertEqual(
            gate.decision(run_record(), job_record(), annotations() + [benign], **args),
            "waived",
        )

    def test_waiver_rejects_other_failures_and_missing_evidence(self):
        args = {"run_id": 100, "attempt": 2, "sha": SHA}
        cases = [
            (run_record(conclusion="timed_out"), job_record(), annotations()),
            (run_record(), job_record(conclusion="failure"), annotations()),
            (run_record(), job_record(steps=[{"name": "build"}]), annotations()),
            (run_record(), job_record(runner_id=42), annotations()),
            (run_record(), job_record(labels=["macos-latest"]), annotations()),
            (run_record(), job_record(run_attempt=1), annotations()),
            (run_record(), job_record(head_sha="b" * 40), annotations()),
            (run_record(), job_record(), annotations()[1:]),
            (
                run_record(),
                job_record(),
                annotations()
                + [
                    {
                        "path": ".github",
                        "title": "",
                        "annotation_level": "failure",
                        "message": "another error",
                    }
                ],
            ),
            (
                run_record(),
                job_record(),
                annotations()
                + [
                    {
                        "path": ".github",
                        "title": "",
                        "annotation_level": "warning",
                        "message": "unexpected warning",
                    }
                ],
            ),
            (
                run_record(),
                job_record(),
                annotations()
                + [
                    {
                        "path": ".github",
                        "title": "",
                        "annotation_level": "notice",
                        "message": "Job cancelled by the user",
                    }
                ],
            ),
            (
                run_record(),
                job_record(),
                [{**annotations()[0], "path": "README.md"}, annotations()[1]],
            ),
        ]
        for run, job, notes in cases:
            with (
                self.subTest(run=run, job=job, notes=notes),
                self.assertRaises(gate.GateError),
            ):
                gate.decision(run, job, notes, **args)

    def test_full_gate_uses_repository_runs_pins_attempt_and_job_check(self):
        requested = []

        def fake_api(path, *, paginate=False):
            requested.append((path, paginate))
            if "/actions/runs?" in path:
                return [{"total_count": 1, "workflow_runs": [run_record()]}]
            if "/attempts/2/jobs?" in path:
                return [{"total_count": 1, "jobs": [job_record()]}]
            if "/check-runs/200/annotations?" in path:
                return [annotations()]
            if path.endswith("/actions/runs/100"):
                return run_record()
            self.fail(f"unexpected request {path}")

        with mock.patch.object(gate, "api", side_effect=fake_api):
            self.assertEqual(
                gate.gate(REPO, SHA, "pull_request", TITLE), ("waived", 100, 2, 200)
            )
        self.assertTrue(
            any(
                "head_sha=" + SHA in path and "event=pull_request" in path
                for path, _ in requested
            )
        )
        self.assertTrue(any("/attempts/2/jobs?" in path for path, _ in requested))

    def test_rejects_multiple_matching_workers_and_changed_attempt(self):
        with (
            mock.patch.object(
                gate, "runs", return_value=[run_record(), run_record(id=101)]
            ),
            self.assertRaises(gate.GateError),
        ):
            gate.gate(REPO, SHA, "pull_request", TITLE)
        with (
            mock.patch.object(gate, "runs", return_value=[run_record()]),
            mock.patch.object(gate, "api", return_value=run_record(run_attempt=3)),
            self.assertRaises(gate.GateError),
        ):
            gate.gate(REPO, SHA, "pull_request", TITLE)

    def test_rejects_github_concurrency_cancellation_notices(self):
        for message in (
            "Canceling since a higher priority waiting request exists",
            "Cancelling the job",
            "Superseded by a newer run",
        ):
            extra = {
                "path": ".github",
                "title": "",
                "annotation_level": "notice",
                "message": message,
            }
            with self.subTest(message=message), self.assertRaises(gate.GateError):
                gate.decision(
                    run_record(),
                    job_record(),
                    annotations() + [extra],
                    run_id=100,
                    attempt=2,
                    sha=SHA,
                )

    def test_known_job_failure_includes_direct_job_link(self):
        def fake_api(path, *, paginate=False):
            if "/actions/runs?" in path:
                return [{"total_count": 1, "workflow_runs": [run_record()]}]
            if "/attempts/2/jobs?" in path:
                return [{"total_count": 1, "jobs": [job_record(conclusion="failure")]}]
            if "/check-runs/200/annotations?" in path:
                return [annotations()]
            return run_record()

        with (
            mock.patch.object(gate, "api", side_effect=fake_api),
            self.assertRaises(gate.GateError) as error,
        ):
            gate.gate(REPO, SHA, "pull_request", TITLE)
        self.assertIn(
            "https://github.com/owner/repo/actions/runs/100/job/200",
            str(error.exception),
        )

    def test_matching_requires_exact_workflow_event_head_and_title(self):
        self.assertTrue(gate.matches(run_record(), SHA, "pull_request", TITLE))
        for run in (
            run_record(path=".github/workflows/other.yml"),
            run_record(event="push"),
            run_record(head_sha="b" * 40),
            run_record(display_title="other"),
        ):
            self.assertFalse(gate.matches(run, SHA, "pull_request", TITLE))

    def test_api_failure_is_sanitized(self):
        with (
            mock.patch.object(
                gate.subprocess,
                "run",
                side_effect=subprocess.CalledProcessError(1, "gh", stderr="SECRET"),
            ),
            self.assertRaises(gate.GateError) as error,
        ):
            gate.api("repos/owner/repo/actions/runs")
        self.assertNotIn("SECRET", str(error.exception))
