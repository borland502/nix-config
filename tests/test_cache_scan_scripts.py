import contextlib
import importlib.util
import io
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


if __name__ == "__main__":
    unittest.main()
