"""Offline checks for the web-google-messages-spam page helpers.

The helper runs inside messages.google.com, so only its pure functions are
exercised here, through Node with synthetic fixtures (555 numbers, invented
text). The DOM half is validated against the live page, not in CI.
"""

from __future__ import annotations

import json
from pathlib import Path
import shutil
import subprocess
import unittest

HELPER = (
    Path(__file__).parents[1]
    / "ai-tools"
    / "skills"
    / "web-google-messages-spam"
    / "scripts"
    / "gmessages.js"
)

# Wednesday, so weekday labels resolve to known offsets.
NOW = "2026-12-02T12:00:00"


def run_node(expression: str) -> object:
    node = shutil.which("node")
    if node is None:
        raise unittest.SkipTest("node is not on PATH")
    script = (
        f"const gm = require({json.dumps(str(HELPER))});"
        f"const now = new Date({json.dumps(NOW)});"
        f"process.stdout.write(JSON.stringify({expression}));"
    )
    result = subprocess.run(
        [node, "-e", script], capture_output=True, text=True, check=True, timeout=30
    )
    return json.loads(result.stdout)


class ClassifyTests(unittest.TestCase):
    CASES = [
        (
            "(555) 010-0001",
            "Chip in $5 for the runoff before midnight: secure.actblue.com/x Stop2End",
            "political",
        ),
        (
            "(555) 010-0002",
            "Official membership poll closes today, your answer counts",
            "political",
        ),
        (
            "(555) 010-0003",
            "Hi, Amy here. Huge gutter discounts this month. Want a free estimate?",
            "commercial",
        ),
        (
            "(555) 010-0004",
            "Are you open to selling your home on Elm St?",
            "commercial",
        ),
        (
            "(555) 010-0005",
            "Hello, Lucy from the hiring team. Several roles that may suit you.",
            "commercial",
        ),
        (
            "(555) 010-0006",
            "Your gift to Project HOPE delivers care. Stop to End",
            "charity",
        ),
        ("55501", "Your order is ready for pickup at the store", "transactional"),
        ("55502", "Your verification code is 123456", "transactional"),
        ("(555) 010-0007", "Excuse me, my friend, who are you?", "scam-opener"),
        ("(555) 010-0008", "Picture", "picture"),
        ("(555) 010-0009", "Sounds good, see you then", "unknown"),
        ("(555) 010-0011", "You: At the circle", "replied"),
        # Charity appeals share the campaign vendors' opt-out keyword.
        (
            "(555) 010-0016",
            "Winter is coming for refugee families. Donate now. UNHCR Stop2End",
            "charity",
        ),
        # Seen live: a care reminder that mentions an insurance card is not a sale.
        (
            "(555) 010-0012",
            "Your virtual visit is in 15 minutes. Have your health insurance card ready.",
            "transactional",
        ),
        (
            "(555) 010-0013",
            "Hi, Sarah here. We provide well priced Health ins. Okay to share an estimate?",
            "commercial",
        ),
        (
            "(555) 010-0014",
            "2026 health plans from leading providers are open. Reply YES",
            "commercial",
        ),
        (
            "(555) 010-0015",
            "Take the official 2026 GOP survey before it closes",
            "political",
        ),
        ("Pat Example", "Vote in the runoff!", "contact-or-group"),
        ("Pat Example, (555) 010-0010", "Chip in for the campaign", "contact-or-group"),
        ("someone@example.com", "Business funding available, low rates", "commercial"),
    ]

    def test_categories(self) -> None:
        calls = ",".join(
            f"gm.classify({json.dumps(s)}, {json.dumps(t)}).cat"
            for s, t, _ in self.CASES
        )
        got = run_node(f"[{calls}]")
        self.assertEqual(got, [cat for _, _, cat in self.CASES])

    def test_sanitize_strips_links_and_query_strings(self) -> None:
        got = run_node(
            'gm.sanitize("Give now: https://x.example/a?b=1&c=2 or t.example.io/q?z=9 thanks", 80)'
        )
        self.assertNotRegex(got, r"[?=&]")
        self.assertIn("[link]", got)
        self.assertTrue(got.endswith("thanks"))


class DateAndStopPlanTests(unittest.TestCase):
    def test_unparseable_labels_are_null(self) -> None:
        got = run_node("['Picture', 'Hello', ''].map(l => gm.parseListDate(l, now))")
        self.assertEqual(got, [None, None, None])

    def test_whole_days_old(self) -> None:
        labels = [
            "Now",
            "3 min",
            "7:18 AM",
            "Tue",
            "Wednesday",
            "Thu",
            "Yesterday",
            "Nov 25",
            "Dec 9",
            "12/9/24",
        ]
        got = run_node(
            f"{json.dumps(labels)}.map(l => Math.floor((now - gm.parseListDate(l, now)) / 86400000))"
        )
        # A weekday label means the last such day before today; a same-weekday
        # label is a week ago. "Dec 9" after Dec 2 resolves to the prior year.
        self.assertEqual(got, [0, 0, 0, 1, 7, 6, 1, 7, 358, 723])

    def test_stop_plan(self) -> None:
        rows = [
            {"sender": "(555) 010-0001", "when": "Tue"},
            {"sender": "(555) 010-0002", "when": "Aug 12"},
            {"sender": "(555) 010-0003", "when": "7/25/22"},
            {"sender": "someone@example.com", "when": "Tue"},
            {"sender": "Pat Example", "when": "Tue"},
            {"sender": "(555) 010-0004", "when": "Picture"},
            {"sender": "55501", "when": "Nov 20"},
            # Recent, but a reply would confirm the number to a scammer.
            {"sender": "(555) 010-0005", "when": "Tue", "cat": "scam-opener"},
        ]
        got = run_node(f"{json.dumps(rows)}.map(r => gm.stopPlan(r, now).stop)")
        self.assertEqual(got, [True, False, False, False, False, False, True, False])


def candidate(i: int, cat: str = "commercial") -> dict[str, object]:
    return {
        "i": i,
        "sender": f"(555) 010-{i:04d}",
        "when": "Tue",
        "href": f"/web/conversations/{i}",
        "cat": cat,
    }


class TargetTests(unittest.TestCase):
    def run_target(self, cands: list[dict[str, object]], body: str) -> object:
        return run_node(f"(() => {{ gm.cands = {json.dumps(cands)}; {body} }})()")

    def test_targets_resolve_through_triage_snapshot(self) -> None:
        got = self.run_target(
            [candidate(3), candidate(7, "scam-opener")],
            "const out = gm.target([7, 3], now);"
            "let err = ''; try { gm.target([5], now); } catch (e) { err = e.message; }"
            "return { out, hrefs: gm.t.map(x => x.href), err };",
        )
        self.assertEqual(
            got["out"].split("\n"),
            [
                "targets 2 stop 1 block-only 1",
                "0|7|(555) 010-0007|BLOCK-ONLY scam opener",
                "1|3|(555) 010-0003|STOP 1d old",
            ],
        )
        # A failed call leaves the earlier targets frozen.
        self.assertEqual(got["hrefs"], ["/web/conversations/7", "/web/conversations/3"])
        self.assertIn("row 5 is not a triage candidate", got["err"])

    def test_plans_page_under_output_cap(self) -> None:
        got = self.run_target(
            [candidate(i) for i in range(30)],
            "const first = gm.target([...Array(30).keys()], now);"
            "return { first, last: gm.plans(24) };",
        )
        first = got["first"].split("\n")
        self.assertEqual(len(first), 14)
        self.assertEqual(first[-1], "18 more: __gm.plans(12)")
        self.assertLess(len(got["first"]), 900)
        self.assertEqual(len(got["last"].split("\n")), 6)


if __name__ == "__main__":
    unittest.main()
