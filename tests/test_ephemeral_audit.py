"""Offline contract tests for the branch environment inventory."""

import io
import json
import runpy
import subprocess
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest.mock import patch

SCRIPT = (
    Path(__file__).resolve().parents[1]
    / "chezmoi/dot_local/bin/executable_ephemeral-audit"
)


def stack(stage, **fields):
    return dict(
        StackName="demo-" + stage,
        StackStatus="CREATE_COMPLETE",
        CreationTime="2026-01-02T00:00:00Z",
        **fields,
    )


def pr(stage, sha, base, merged=True):
    return {
        "number": 7,
        "user": {"login": "reviewer"},
        "head": {"ref": stage, "sha": sha, "repo": {"full_name": "sample/demo"}},
        "base": {"ref": base},
        "state": "closed" if merged else "open",
        "merged_at": "2026-01-01" if merged else None,
    }


def service(name, desired, running):
    return {
        "serviceName": name,
        "desiredCount": desired,
        "runningCount": running,
        "pendingCount": 0,
        "status": "ACTIVE",
    }


class EnvironmentAudit(unittest.TestCase):
    def setUp(self):
        self.audit = runpy.run_path(str(SCRIPT))

    def test_activity_requires_both_services(self):
        classify = self.audit["activity"]
        for counts, state in [
            ([(0, 0), (0, 0)], "stopped"),
            ([(1, 1), (1, 1)], "running"),
            ([(1, 0), (1, 1)], "partial"),
            ([(1, 1), (0, 0)], "partial"),
            ([(0, 0)], "unknown"),
        ]:
            services = [
                service(name, *pair) for name, pair in zip(["web", "data"], counts)
            ]
            self.assertEqual(classify(services), state)

    def test_merged_pull_must_cover_tip_and_target(self):
        check = self.audit["merge_checks"]
        heads = {"main": "base", "next": "other", "topic": "tip"}
        pulls = [pr("topic", "old", "main"), pr("topic", "tip", "next")]
        compare = lambda base, head: "diverged"
        checks = check("topic", heads, pulls, ["main"], compare)
        self.assertEqual(checks, {"main": "diverged", "next": "merged"})
        self.assertEqual(
            check("topic", heads, [], ["main"], lambda *_: "behind"),
            {"main": "contained"},
        )
        self.assertEqual(
            check("topic", heads, [], ["missing"], compare), {"missing": "unknown"}
        )
        self.assertEqual(
            check("topic", heads, [], ["main"], lambda *_: "identical"),
            {"main": "same-tip"},
        )

    def test_containment_uses_only_confirmed_live_tips(self):
        with tempfile.TemporaryDirectory() as folder:

            def git(*args):
                return subprocess.check_output(
                    [
                        "git",
                        "-C",
                        folder,
                        "-c",
                        "user.name=Test",
                        "-c",
                        "user.email=test@example.org",
                        "-c",
                        "commit.gpgsign=false",
                        "-c",
                        "core.hooksPath=/dev/null",
                        *args,
                    ],
                    text=True,
                ).strip()

            git("init", "-q", "-b", "next")
            git("commit", "--allow-empty", "-qm", "topic")
            tip = git("rev-parse", "HEAD")
            git("commit", "--allow-empty", "-qm", "followup")
            head = git("rev-parse", "HEAD")
            heads = {"topic": tip, "same": tip, "next": head, "other": "a" * 40}
            self.assertEqual(
                self.audit["containing_branches"](tip, heads, folder), ["next"]
            )
            heads["next"] = "b" * 40
            self.assertEqual(self.audit["containing_branches"](tip, heads, folder), [])

    def inventory(self, *options, fail=False, no_cluster=False, pr_fail=False):
        stacks = [
            stack("gone"),
            stack("zed"),
            stack("alpha"),
            stack("again"),
            stack("main"),
            stack("dev2"),
            stack("localdev-foo"),
            stack("nested", ParentId="root"),
            dict(stack("removed"), StackStatus="DELETE_IN_PROGRESS"),
        ]
        heads = {"main": "base", "zed": "z", "alpha": "a", "again": "a"}

        def fixture(*args):
            cmd = " ".join(args)
            if "describe-stacks" in cmd:
                return {"Stacks": stacks}
            if "describe-services" in cmd:
                if no_cluster:
                    raise self.audit["LookupFailure"]("(ClusterNotFoundException)")
                if "demo-gone-cluster" in cmd:
                    return {"failures": [{"reason": "MISSING"}], "services": []}
                return {"services": [service("web", 1, 1), service("data", 1, 1)]}
            if "repo view" in cmd:
                return {
                    "nameWithOwner": "sample/demo",
                    "defaultBranchRef": {"name": "main"},
                }
            if "api user" in cmd:
                return {"login": "alex"}
            if "/branches?" in cmd:
                return [
                    [{"name": name, "commit": {"sha": sha}}]
                    for name, sha in heads.items()
                ]
            if "/pulls?" in cmd:
                if pr_fail:
                    raise self.audit["LookupFailure"]("HTTP 403")
                if "gone" in cmd:
                    return [[pr("gone", "old", "main")]]
                if "again" in cmd:
                    merged = pr("again", "a", "main")
                    merged["user"]["login"] = "alex"
                    return [[merged]]
                if "alpha" in cmd:
                    return [[pr("alpha", "old", "main")]]
                return [[pr("zed", "z", "main", False), pr("zed-extra", "z", "main")]]
            if "/commits/" in cmd:
                name = "Zoë" if "/commits/z" in cmd else "alex"
                return {
                    "author": {"login": name},
                    "commit": {
                        "author": {"name": name},
                        "committer": {"date": "2026-01-03T01:00:00Z"},
                    },
                }
            if "/compare/" in cmd:
                if fail:
                    raise self.audit["LookupFailure"]("HTTP 403")
                self.assertIn("base...", cmd)
                return {"status": "ahead"}
            self.fail(cmd)

        buf = io.StringIO()
        main = self.audit["main"]
        with (
            patch.dict(main.__globals__, {"read_json": fixture}),
            redirect_stdout(buf),
            redirect_stderr(io.StringIO()),
        ):
            result = main(list(options))
        self.assertEqual(result, 2 if fail or pr_fail else 0)
        return buf.getvalue()

    def test_failed_comparison_is_not_unmerged(self):
        rows = json.loads(self.inventory("--json", "--stage", "alpha", fail=True))
        self.assertEqual(rows[0]["merges"], {"main": "unknown"})
        self.assertIsNone(rows[0]["merged_to_main"])
        self.assertIn("HTTP 403", rows[0]["errors"][0])

    def test_main_decision_uses_latest_tip_and_reliable_lookup(self):
        rows = json.loads(self.inventory("--json"))
        self.assertEqual(
            {row["stage"]: row["merged_to_main"] for row in rows},
            {"again": True, "alpha": False, "zed": False, "gone": None},
        )
        failed = json.loads(self.inventory("--json", "--stage", "alpha", pr_fail=True))
        self.assertIsNone(failed[0]["merged_to_main"])
        decision = self.audit["main_merge_status"]
        for relation in ("same-tip", "contained", "merged"):
            self.assertIs(decision(relation, True), True)
        for relation in ("ahead", "diverged"):
            self.assertIs(decision(relation, True), False)
            self.assertIsNone(decision(relation, False))
        self.assertIsNone(decision("unknown", True))

    def test_main_column_in_terminal_and_slack(self):
        for options in ([], ["--slack"]):
            output = self.inventory(*options)
            self.assertIn("IN MAIN", output)
            self.assertNotIn("main=", output)
            self.assertNotIn("ahead", output)
            self.assertRegex(output, r"again\s+.*\bYes\b")
            self.assertRegex(output, r"alpha\s+.*\bNo\b")
            self.assertRegex(output, r"gone\s+.*\bUnknown\b")
            if options:
                self.assertEqual(output.count("```"), 2)
                self.assertLess(output.index("alex"), output.index("Zoë"))

    def test_missing_cluster_is_distinct_from_stopped_and_failed_lookup(self):
        rows = json.loads(self.inventory("--json", "--stage", "gone", no_cluster=True))
        self.assertEqual(rows[0]["activity"], "no-cluster")
        self.assertEqual(rows[0]["errors"], [])

    def test_table_and_json_order_and_attribution(self):
        rows = json.loads(self.inventory("--json"))
        self.assertEqual([r["stage"] for r in rows], ["again", "alpha", "zed", "gone"])
        self.assertEqual(rows[2]["owner"], "reviewer")
        self.assertEqual(rows[2]["author"], "Zoë")
        self.assertEqual(rows[2]["merges"], {"main": "ahead"})
        self.assertEqual(rows[3]["branch"], "missing")
        self.assertEqual(rows[3]["owner_source"], "prior PR")
        self.assertEqual(rows[3]["merges"], {"main": "unknown"})
        self.assertEqual(rows[3]["activity"], "unknown")
        self.assertEqual(rows[0]["same_tip_as"], ["alpha"])
        table = self.inventory()
        self.assertLess(table.index("alex"), table.index("Zoë"))
        self.assertEqual(
            [r["stage"] for r in json.loads(self.inventory("--json", "--mine"))],
            ["again", "alpha"],
        )
        self.assertEqual(
            len(json.loads(self.inventory("--json", "--author", "ZOË"))), 1
        )
        self.assertEqual(
            len(json.loads(self.inventory("--json", "--stage", "alpha"))), 1
        )
