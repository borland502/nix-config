"""Regression tests for retrying unreadable cache logs."""

import importlib.util
import os
import subprocess
import sys
import tempfile
import unittest
from contextlib import closing
from pathlib import Path
from unittest import mock

LIB = Path(__file__).resolve().parents[1] / "chezmoi/dot_local/lib"
sys.path.insert(0, str(LIB))
spec = importlib.util.spec_from_file_location(
    "cache_scan_log_test", LIB / "cache_scan.py"
)
scanner = importlib.util.module_from_spec(spec)
spec.loader.exec_module(scanner)


class LogIndexTests(unittest.TestCase):
    def test_failed_decompression_is_retried_with_same_source_signature(self):
        with (
            tempfile.TemporaryDirectory() as tmp,
            mock.patch.dict(os.environ, XDG_CACHE_HOME=tmp),
            closing(scanner.EventIndex(Path(tmp))) as index,
        ):
            root = Path(tmp) / "logs"
            root.mkdir()
            source = root / "session_recovery.log.zst"
            source.write_bytes(b"fixture")
            failed = subprocess.CompletedProcess([], 1, "", "failure")
            success = subprocess.CompletedProcess(
                [],
                0,
                "## [2026-12-16T12:00:00] status=stderr\nCMD: false\nSTDERR:\nPermission denied\n",
                "",
            )
            with mock.patch.object(
                scanner.subprocess, "run", side_effect=[failed, success]
            ):
                self.assertEqual(
                    list(scanner.log_events([root], index, lambda e: True)), []
                )
                index.save()
                self.assertEqual(
                    index.db.execute("SELECT count(*) FROM event_sources").fetchone()[
                        0
                    ],
                    0,
                )
                recovered = list(scanner.log_events([root], index, lambda e: True))
            self.assertEqual(len(recovered), 1)
            self.assertIn("Permission denied", recovered[0].output)

    def test_failed_plain_read_is_retried_with_same_source_signature(self):
        with (
            tempfile.TemporaryDirectory() as tmp,
            mock.patch.dict(os.environ, XDG_CACHE_HOME=tmp),
            closing(scanner.EventIndex(Path(tmp))) as index,
        ):
            root = Path(tmp) / "logs"
            root.mkdir()
            source = root / "session_recovery.log"
            source.write_text(
                "## [2026-12-16T12:00:00] status=stderr\nCMD: false\nSTDERR:\nPermission denied\n"
            )
            original = Path.read_text
            with mock.patch.object(Path, "read_text", side_effect=OSError("transient")):
                self.assertEqual(
                    list(scanner.log_events([root], index, lambda e: True)), []
                )
                index.save()
                self.assertEqual(
                    index.db.execute("SELECT count(*) FROM event_sources").fetchone()[
                        0
                    ],
                    0,
                )
            self.assertIs(Path.read_text, original)
            recovered = list(scanner.log_events([root], index, lambda e: True))
            self.assertEqual(len(recovered), 1)
            self.assertIn("Permission denied", recovered[0].output)


if __name__ == "__main__":
    unittest.main()
