import contextlib
import datetime as dt
import importlib.util
import io
import json
import os
import sqlite3
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

LIB = Path(__file__).resolve().parents[1] / "chezmoi/dot_local/lib"
sys.path.insert(0, str(LIB))
spec = importlib.util.spec_from_file_location("cache_scan", LIB / "cache_scan.py")
scanner = importlib.util.module_from_spec(spec)
spec.loader.exec_module(scanner)


class Index:
    def __init__(self):
        self.db = sqlite3.connect(":memory:")
        self.warned = False

    def warn(self):
        self.warned = True


class ScriptIndexTests(unittest.TestCase):
    def make_index(self):
        index = Index()
        self.addCleanup(lambda: index.db.close())
        return index

    def test_warm_scan_and_changed_and_removed_files(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            one, two = root / "review.py", root / "review2.py"
            one.write_text("gh pr view\n")
            two.write_text("gh pr list\n")
            index = self.make_index()

            def scan():
                with contextlib.redirect_stdout(io.StringIO()) as output:
                    try:
                        scanner.families([root], 0, "", 10, index)
                    except TypeError as exc:
                        self.fail(f"script index interface unavailable: {exc}")
                return output.getvalue()

            cold = scan()
            with mock.patch.object(scanner, "read", wraps=scanner.read) as read:
                self.assertEqual(cold, scan())
                self.assertEqual(read.call_count, 0)
                one.write_text("aws ecs list\n")
                two.unlink()
                scan()
                self.assertEqual(read.call_count, 1)
            rows = index.db.execute(
                "SELECT path, family FROM script_artifacts"
            ).fetchall()
            self.assertEqual(rows, [(str(one), "github-review")])
            self.assertNotIn("aws ecs", "\n".join(index.db.iterdump()))

    def test_changed_filtered_file_does_not_leave_stale_analytics(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            script = root / "helper.sh"
            script.write_text("gh pr view\n")
            index = self.make_index()
            with contextlib.redirect_stdout(io.StringIO()):
                scanner.families([root], 0, "", 10, index)
                script.write_text("different content\n")
                scanner.families([root], float("inf"), "", 10, index)
            self.assertEqual(
                index.db.execute("SELECT count(*) FROM script_artifacts").fetchone()[0],
                0,
            )

    def test_compressed_duplicate_and_unavailable_index(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            raw = root / "review.sh"
            raw.write_text("gh pr view\n")
            subprocess.run(["zstd", "-q", "-k", str(raw)], check=True)
            index = self.make_index()
            with contextlib.redirect_stdout(io.StringIO()) as output:
                scanner.families([root], 0, "", 10, index)
            self.assertIn("candidates=2 unique=1 duplicates=1", output.getvalue())
            index.db.execute("DROP TABLE script_artifacts")
            index.db.execute("CREATE TABLE script_artifacts (invalid TEXT)")
            with contextlib.redirect_stdout(io.StringIO()) as fallback:
                scanner.families([root], 0, "", 10, index)
            self.assertEqual(output.getvalue(), fallback.getvalue())
            self.assertTrue(index.warned)

    def test_locked_writer_falls_back_to_source(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "scripts"
            root.mkdir()
            script = root / "helper.sh"
            script.write_text("gh pr view\n")
            index = self.make_index()
            index.db.close()
            database = Path(tmp) / "index.sqlite3"
            index.db = sqlite3.connect(database, timeout=0)
            with contextlib.redirect_stdout(io.StringIO()):
                scanner.families([root], 0, "", 10, index)
            locker = sqlite3.connect(database, timeout=0)
            try:
                locker.execute("BEGIN IMMEDIATE")
                script.write_text("aws ecs list\n")
                with contextlib.redirect_stdout(io.StringIO()) as output:
                    scanner.families([root], 0, "", 10, index)
                self.assertIn("candidates=1 unique=1", output.getvalue())
                self.assertTrue(index.warned)
            finally:
                locker.rollback()
                locker.close()
                index.db.close()

    def test_missing_scanned_root_removes_its_metadata(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "scripts"
            root.mkdir()
            script = root / "helper.sh"
            script.write_text("gh pr view\n")
            index = self.make_index()
            with contextlib.redirect_stdout(io.StringIO()):
                scanner.families([root], 0, "", 10, index)
                script.unlink()
                root.rmdir()
                scanner.families([], 0, "", 10, index)
            self.assertEqual(
                index.db.execute("SELECT count(*) FROM script_artifacts").fetchone()[0],
                0,
            )

    def test_other_writer_can_commit_during_script_reads(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "scripts"
            root.mkdir()
            (root / "a.sh").write_text("gh pr view\n")
            (root / "b.sh").write_text("aws ecs list\n")
            index = self.make_index()
            index.db.close()
            database = Path(tmp) / "index.sqlite3"
            index.db = sqlite3.connect(database, timeout=0)
            real_read = scanner.read
            calls = []

            def read_with_writer(path):
                calls.append(path)
                if len(calls) == 2:
                    with contextlib.closing(
                        sqlite3.connect(database, timeout=0)
                    ) as other:
                        other.execute("CREATE TABLE concurrent_writer (value INTEGER)")
                return real_read(path)

            with (
                contextlib.redirect_stdout(io.StringIO()),
                mock.patch.object(scanner, "read", side_effect=read_with_writer),
            ):
                scanner.families([root], 0, "", 10, index)
            self.assertFalse(index.warned)
            self.assertEqual(len(calls), 2)
            index.db.close()

    def test_invalid_family_is_reclassified(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "helper.sh").write_text("gh pr view\n")
            index = self.make_index()
            with contextlib.redirect_stdout(io.StringIO()):
                scanner.families([root], 0, "", 10, index)
                index.db.execute("UPDATE script_artifacts SET family='invalid'")
                with mock.patch.object(scanner, "read", wraps=scanner.read) as read:
                    scanner.families([root], 0, "", 10, index)
                    self.assertEqual(read.call_count, 1)
            self.assertEqual(
                index.db.execute("SELECT family FROM script_artifacts").fetchone()[0],
                "github-review",
            )


class ScriptComparisonTests(unittest.TestCase):
    dates = ("2021-01-01", "2021-01-02", "2021-01-03", "2021-01-03")

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name)
        self.root = self.home / "xdg/codex"
        self.root.mkdir(parents=True)
        self.env = {
            "HOME": str(self.home),
            "PATH": os.environ["PATH"],
            "TZ": "EST5",
            "XDG_CACHE_HOME": str(self.home / "xdg"),
            "PYTHONDONTWRITEBYTECODE": "1",
        }

    def script(self, name, time, body="first", root=None):
        path = (root or self.root) / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(body)
        stamp = int(dt.datetime.fromisoformat(f"2021-01-{time}-05:00").timestamp())
        os.utime(path, (stamp, stamp))
        return path

    def scan(self, *args, success=True):
        result = subprocess.run(
            [str(LIB.parent / "bin/executable_cache-scan"), *args],
            env=self.env,
            check=False,
            capture_output=True,
            text=True,
        )
        if success:
            self.assertEqual(result.returncode, 0, result.stderr)
            return result.stdout
        self.assertNotEqual(result.returncode, 0)
        self.assertNotIn("Traceback", result.stderr)
        return result.stderr

    def test_comparison_counts_body_copies_dates_and_nested_concentration(self):
        self.script("review.py", "01T00:00:00")
        self.script("one/review.py", "01T10:00:00")
        archive = self.script("one/deeper/review.py", "02T23:59:59", "second")
        subprocess.run(["zstd", "-q", "-k", str(archive)], check=True)
        self.script("two/review.py", "02T12:00:00", "third")
        self.script("other/review.py", "03T00:00:00")
        self.script("other/aws.py", "03T23:59:59", "fourth")
        self.script("excluded.py", "04T00:00:00")
        self.script("node_modules/review.py", "01T12:00:00")
        args = ("--scripts", "--compare", *self.dates)
        output = self.scan(*args, "--json")
        self.assertNotIn(str(self.root), output)
        data = json.loads(output)
        self.assertIn("modification", data["basis"])
        self.assertEqual(data["shared_digests"], 1)
        first, second = data["windows"]
        self.assertEqual(
            first["totals"],
            {
                "candidates": 5,
                "unique": 3,
                "duplicates": 2,
                "active_days": 2,
                "root": 1,
                "nested": 4,
                "largest_subtree_share": 0.6,
            },
        )
        self.assertEqual((first["start"], first["end"]), self.dates[:2])
        self.assertEqual(first["families"]["github-review"], first["totals"])
        self.assertEqual(second["totals"]["candidates"], 2)
        self.assertEqual(second["totals"]["largest_subtree_share"], 1)
        self.assertEqual(second["families"]["cloud-triage"]["unique"], 1)
        text = self.scan(*args, "--limit", "1")
        self.assertIn("modification", text)
        self.assertIn("execution", text)
        self.assertIn("github-review", text)
        self.assertNotIn("cloud-triage", text)
        self.assertIn("largest_subtree_share=60.0%", text)

    def test_same_body_in_different_roots_and_families(self):
        self.script("batch/review.py", "01T08:00:00")
        self.script("batch/aws.py", "01T10:00:00", root=self.home / "xdg/claude")
        args = ("--scripts", "--compare", *self.dates[:2], *self.dates[:2], "--json")
        first, overlap = json.loads(self.scan(*args))["windows"]
        self.assertEqual(first, overlap)
        self.assertEqual(first["totals"]["largest_subtree_share"], 0.5)
        self.assertEqual(first["totals"]["unique"], 1)
        self.assertEqual(first["totals"]["duplicates"], 1)
        self.assertEqual(first["families"]["github-review"]["unique"], 1)
        self.assertEqual(first["families"]["cloud-triage"]["unique"], 1)

    def test_comparison_reuses_warm_metadata_for_archived_bodies(self):
        script = self.script("review.sh", "01T10:00:00")
        subprocess.run(["zstd", "-q", "-k", str(script)], check=True)
        script.unlink()
        args = ("--scripts", "--compare", *self.dates, "--json", "--limit", "0")
        cold = self.scan(*args)
        first, empty = json.loads(cold)["windows"]
        self.assertEqual(first["totals"]["candidates"], 1)
        self.assertEqual(first["totals"]["largest_subtree_share"], 0)
        self.assertEqual(first["families"], {})
        self.assertTrue(all(value == 0 for value in empty["totals"].values()))
        # A second invocation must succeed even if decompression is unavailable.
        stub = self.home / "zstdcat"
        stub.write_text("#!/bin/sh\nexit 1\n")
        stub.chmod(0o700)
        self.env["PATH"] = str(self.home) + os.pathsep + self.env["PATH"]
        self.assertEqual(self.scan(*args), cold)

    def test_comparison_rejects_invalid_ranges_and_incompatible_modes(self):
        flags = ("--scripts", "--compare")
        for args in [
            (*flags, *self.dates[:-1]),
            (*flags, "2021-02-29", *self.dates[1:]),
            (*flags, "20210101", *self.dates[1:]),
            (*flags, "2021-01-05", *self.dates[1:]),
            (*flags, *self.dates[:-1], "2021-01-02"),
            (*flags, *self.dates, "--days", "10"),
            (*flags, *self.dates, "--date", "2021-01-02"),
            (*flags, *self.dates, "--audit"),
            ("--compare", *self.dates),
            ("--scripts", "--json"),
        ]:
            with self.subTest(args=args):
                self.assertIn("--", self.scan(*args, success=False))
        self.assertFalse((self.home / "xdg/agent-scan-index").exists())


if __name__ == "__main__":
    unittest.main()
