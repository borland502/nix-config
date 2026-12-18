from __future__ import annotations

import json
import stat
import sys
import tempfile
import unittest
from datetime import UTC, datetime, timedelta
from pathlib import Path
from unittest.mock import patch

sys.path.insert(
    0,
    str(
        Path(__file__).resolve().parents[1]
        / "ai-tools"
        / "skills"
        / "codex-usage"
        / "scripts"
    ),
)
try:
    import codex_daily as daily
finally:
    sys.path.pop(0)


class DailyUsageTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.file = Path(tmp.name) / "private" / "daily.json"
        self.start = datetime(2026, 1, 1, 0, 5, tzinfo=UTC)
        self.reset = int(self.start.timestamp()) + 31 * 86400
        self.api = self.enterContext(patch.object(daily, "request_rate_limits"))
        self.send = self.enterContext(patch.object(daily, "notify"))

    def run_day(self, day, used, reset=None):
        self.api.return_value = {
            "accountId": "never-save-this",
            "rateLimitsByLimitId": {
                "codex": {
                    "individualLimit": {
                        "used": used,
                        "limit": "100",
                        "resetsAt": self.reset if reset is None else reset,
                    }
                }
            },
        }
        daily.check(self.file, "codex", self.start + timedelta(days=day))
        return json.loads(self.file.read_text())[-1]

    def test_baseline_gap_and_private_history(self):
        first = self.run_day(0, "12.34")
        self.assertIsNone(first["delta"])
        later = self.run_day(3, "23.45")
        self.assertEqual(later["delta"], "11.11")
        self.assertEqual(later["since"], first["observed_at"])
        self.assertNotIn("never-save-this", self.file.read_text())
        self.assertEqual(stat.S_IMODE(self.file.parent.stat().st_mode), 0o700)
        self.assertEqual(stat.S_IMODE(self.file.stat().st_mode), 0o600)
        self.send.assert_not_called()

    def test_threshold_once_per_period_including_login(self):
        self.run_day(0, "79.9999")
        self.send.assert_not_called()
        self.run_day(1, "80")
        self.run_day(1, "81")
        self.assertEqual(self.api.call_count, 2)
        self.run_day(2, "95")
        self.send.assert_called_once()
        new = self.run_day(31, "81", self.reset + 28 * 86400)
        self.assertIsNone(new["delta"])
        self.assertEqual(self.send.call_count, 2)

    def test_first_reading_high_and_counter_correction(self):
        self.run_day(0, "81")
        self.send.assert_called_once()
        self.assertIsNone(self.run_day(1, "45")["delta"])
        self.run_day(2, "88")
        self.send.assert_called_once()

    def test_failure_keeps_last_successful_baseline(self):
        self.run_day(0, "12")
        before = self.file.read_bytes()
        self.api.side_effect = daily.UsageError("offline")
        with self.assertRaises(daily.UsageError):
            self.run_day(1, "15")
        self.api.side_effect = None
        for bad in ("NaN", "Infinity", "-1"):
            with self.assertRaises(daily.UsageError):
                self.run_day(1, bad)
        with self.assertRaises(daily.UsageError):
            self.run_day(1, "50", 0)
        self.assertEqual(self.file.read_bytes(), before)
        self.assertEqual(self.run_day(2, "19")["delta"], "7.00")
        self.send.assert_not_called()

    def test_failed_notification_can_retry_without_new_reading(self):
        self.send.side_effect = OSError("unavailable")
        with self.assertRaises(OSError):
            self.run_day(0, "85")
        self.send.side_effect = None
        self.assertTrue(self.run_day(0, "85")["notified"])
        self.api.assert_called_once_with("codex")
        self.assertEqual(self.send.call_count, 2)
        self.assertEqual(len(json.loads(self.file.read_text())), 1)
