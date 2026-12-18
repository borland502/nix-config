"""Exercise the actual sync and purge filters against local rclone aliases only."""

import json
import os
import shutil
import sqlite3
import subprocess
import tempfile
import unittest
from contextlib import closing
from pathlib import Path

SCRIPT = (
    Path(__file__).resolve().parents[1]
    / "chezmoi/dot_local/bin/executable_sync-to-gdrive"
)
REQUIRED = ("rclone", "sops", "age-keygen", "sqlite3", "zsh")


@unittest.skipUnless(
    all(shutil.which(t) for t in REQUIRED), "local backup tools unavailable"
)
class CacheBackupTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.home = self.root / "home"
        self.remote = self.root / "remote"
        destination = next(
            s for s in SCRIPT.read_text().splitlines() if s.startswith("remote_base=")
        )
        self.dotfiles = self.remote / destination.split(":", 1)[1].strip('"')
        self.dotfiles.mkdir(parents=True)
        self.home.mkdir()
        (self.home / ".local").mkdir()
        self.cache = self.home / ".cache"
        self.identity = self.home / ".config/sops/age/keys.txt"
        self.identity.parent.mkdir(parents=True)
        config = self.root / "rclone.conf"
        config.write_text(f"[gdrive]\ntype = alias\nremote = {self.remote}\n")
        self.env = {
            "HOME": str(self.home),
            "PATH": os.environ["PATH"],
            "RCLONE_CONFIG": str(config),
            "SOPS_AGE_KEY_FILE": str(self.identity),
            "TMPDIR": str(self.root),
        }
        self.run_local("age-keygen", "-o", self.identity)
        self.cache.mkdir()
        (self.cache / "copilot").mkdir()
        for name in ("codex", "claude"):
            (self.cache / name).symlink_to("copilot")

    def run_local(self, *args, extra=None, success=True, cwd=None):
        ret = subprocess.run(
            args,
            cwd=cwd or self.root,
            env={**self.env, **(extra or {})},
            check=False,
            capture_output=True,
            text=True,
            timeout=60,
        )
        if success:
            log = self.cache / "claude/rclone-gdrive.log"
            if ret.returncode and log.is_file():
                self.fail(ret.stderr + log.read_text()[-1800:])
            self.assertEqual(ret.returncode, 0, ret.stderr)
        else:
            self.assertNotEqual(ret.returncode, 0)
        return ret.stdout

    def restore(self, name, part="current", *, bucket=None):
        target = self.dotfiles.parent / "agent-cache" / name
        buckets = list(target.glob("encrypted-*"))
        if bucket is None:
            self.assertEqual(len(buckets), 1, name)
            bucket = buckets[0]
        envelope = bucket / "key.sops"
        password = self.run_local(
            "sops",
            "decrypt",
            "--input-type",
            "binary",
            "--output-type",
            "binary",
            envelope,
        ).strip()
        out = self.root / "restored" / bucket.name / name / part
        self.run_local(
            "rclone",
            "copy",
            f":crypt:{part}",
            out,
            extra={
                "RCLONE_CRYPT_REMOTE": str(bucket / "data"),
                "RCLONE_CRYPT_PASSWORD": password,
            },
        )
        return out

    def test_safe_incremental_backup_and_purge(self):
        shared = self.cache / "copilot"
        index = self.cache / "agent-scan-index"
        index.mkdir(mode=0o700)
        (index / "history.key").write_text("private-search-key")
        (self.home / ".config/settings").write_text("regular")
        (self.cache / "excluded").write_text("unrelated")
        (shared / "draft.md.zst").write_text("private-contents")
        (shared / "outside").symlink_to(self.identity)
        for item in (
            "session_a.log.zst",
            "session_a.log",
            "session_a.skills.log.zst",
            "agent-capture/capture/abc.jsonl",
            "runtime/token",
            "file.cookies.zst",
            "file.pem.zst",
            "vault.kdbx.bak.zst",
            "headers.headers.zst",
            ".env",
            "dir/.git/config",
            "node_modules/code.js",
            "secret.key",
            "tmp.db-wal",
            ".aws/credentials",
            ".ssh/config",
            "a/agent-capture/b.json",
            "secrets/item",
            "session-state/raw",
            ".venv/program",
            ".git/refs/test",
            "nested/runtime/auth",
        ):
            file = shared / item
            file.parent.mkdir(exist_ok=True, parents=True)
            file.write_text("local-only")
        with closing(sqlite3.connect(index / "scan.sqlite3")) as db:
            db.execute("create table metadata(v)")
        (index / "foreign.key").write_text("local-only")
        with closing(sqlite3.connect(index / "history.sqlite3")) as db:
            db.execute("pragma journal_mode=wal")
            db.execute("create table t(v)")
            db.execute("insert into t values(123)")
            db.commit()
            self.run_local(SCRIPT, "--dry-run")
            self.assertFalse(any(f.is_file() for f in self.remote.rglob("*")))
            self.assertFalse(
                (self.home / ".local/state/gdrive-sync/last-success").exists()
            )
            self.assertFalse(
                (self.home / ".local/state/gdrive-sync/agent-cache.sops").exists()
            )
            self.run_local(SCRIPT)
        backup = self.dotfiles
        self.assertEqual((backup / ".config/settings").read_text(), "regular")
        self.assertEqual(
            {p.name for p in (backup.parent / "agent-cache").iterdir()},
            {"copilot", "agent-scan-index"},
        )
        for f in self.remote.rglob("*"):
            if f.is_file():
                self.assertNotIn(b"private-", f.read_bytes())
                self.assertNotIn(b"AGE-SECRET-KEY-", f.read_bytes())
        restored = self.restore("copilot")
        self.assertEqual(
            [p.name for p in restored.rglob("*") if p.is_file()], ["draft.md.zst"]
        )
        self.assertEqual((restored / "draft.md.zst").read_text(), "private-contents")
        (snapshot,) = self.restore("agent-scan-index", "snapshots").iterdir()
        self.assertEqual(
            {p.name for p in snapshot.iterdir()},
            {"history.sqlite3", "scan.sqlite3", "history.key", "SHA256SUMS"},
        )
        self.run_local("sha256sum", "-c", "SHA256SUMS", cwd=snapshot)
        with closing(sqlite3.connect(snapshot / "scan.sqlite3")) as db:
            self.assertEqual(
                db.execute("select count(*) from metadata").fetchone(), (0,)
            )
        self.assertEqual((snapshot / "history.key").read_text(), "private-search-key")
        with closing(sqlite3.connect(snapshot / "history.sqlite3")) as db:
            self.assertEqual(db.execute("select v from t").fetchone(), (123,))
        self.assertFalse((snapshot / "history.sqlite3-wal").exists())
        (shared / "draft.md.zst").unlink()
        (shared / "new.sql").write_text("newer")
        (backup / ".cache").mkdir(exist_ok=True)
        (backup / ".cache/junk").write_text("junk")
        legacy = [
            backup / ".cache" / name / "older"
            for name in ("copilot", "claude", "codex", "agent-scan-index")
        ]
        for item in legacy:
            item.parent.mkdir()
            item.write_text("keep")
        self.run_local(SCRIPT)
        self.assertFalse((backup / ".cache/junk").exists())
        self.assertTrue(all(item.read_text() == "keep" for item in legacy))
        shutil.rmtree(restored)
        self.assertEqual(
            {p.name for p in self.restore("copilot").iterdir()},
            {"draft.md.zst", "new.sql"},
        )

    def test_diminished_cache_preserves_existing_backups(self):
        original = self.cache / "copilot/report.md"
        original.write_text("full original report")
        (self.cache / "copilot/only-here.md").write_text("preserved")
        index = self.cache / "agent-scan-index"
        index.mkdir()
        (index / "history.key").write_text("key-original")
        with closing(sqlite3.connect(index / "history.sqlite3")) as db:
            db.execute("create table t(v)")
            db.execute("insert into t values (1), (2)")
            db.commit()
        self.run_local(SCRIPT)
        remote = self.dotfiles.parent / "agent-cache"
        saved = {p: p.read_bytes() for p in remote.rglob("*") if p.is_file()}
        first = {
            name: next((remote / name).iterdir())
            for name in ("copilot", "agent-scan-index")
        }

        # A second installation shares the Drive and age identity, but has
        # fewer files, an older index and a different search key.
        other = self.root / "other"
        (other / ".config").mkdir(parents=True)
        (other / ".local").mkdir()
        (other / ".cache/copilot").mkdir(parents=True)
        (other / ".cache/claude").symlink_to("copilot")
        (other / ".cache/copilot/report.md").write_text("old")
        smaller = other / ".cache/agent-scan-index"
        smaller.mkdir()
        (smaller / "history.key").write_text("key-other")
        with closing(sqlite3.connect(smaller / "history.sqlite3")) as db:
            db.execute("create table t(v)")
        self.run_local(SCRIPT, extra={"HOME": str(other)})
        for name in first:
            self.assertEqual(len(list((remote / name).glob("encrypted-*"))), 2)
        for f, contents in saved.items():
            self.assertEqual(f.read_bytes(), contents)

        # Even if the original installation itself loses data, recovery of
        # every generation must still work, with the correct paired key.
        original.write_text("short")
        (self.cache / "copilot/only-here.md").unlink()
        (index / "history.key").write_text("key-short")
        with closing(sqlite3.connect(index / "history.sqlite3")) as db:
            db.execute("delete from t where v=2")
            db.commit()
        self.run_local(SCRIPT)
        self.run_local(SCRIPT)
        current = self.restore("copilot", bucket=first["copilot"])
        self.assertEqual((current / "report.md").read_text(), "short")
        self.assertEqual((current / "only-here.md").read_text(), "preserved")
        older = self.restore("copilot", "versions", bucket=first["copilot"])
        self.assertEqual(
            [p.read_text() for p in older.rglob("report.md")], ["full original report"]
        )
        snapshots = self.restore(
            "agent-scan-index", "snapshots", bucket=first["agent-scan-index"]
        )
        self.assertEqual(len(list(snapshots.iterdir())), 2)
        recovered = {}
        for snapshot in snapshots.iterdir():
            self.run_local("sha256sum", "-c", "SHA256SUMS", cwd=snapshot)
            with closing(sqlite3.connect(snapshot / "history.sqlite3")) as db:
                recovered[(snapshot / "history.key").read_text()] = db.execute(
                    "select count(*) from t"
                ).fetchone()[0]
        self.assertEqual(recovered, {"key-original": 2, "key-short": 1})

    def test_recovered_snapshot_searches_alongside_new_local_history(self):
        scan = SCRIPT.with_name("executable_cache-scan")
        src = self.home / ".config/claude/history.jsonl"
        src.parent.mkdir()
        src.write_text(
            '{"display":"archive marker","sessionId":"a","timestamp":"2021-05-11T10:00:00Z"}\n'
        )
        self.run_local(scan, "--history", "refresh")
        self.run_local(SCRIPT)
        (snapshot,) = self.restore("agent-scan-index", "snapshots").iterdir()
        self.run_local("sha256sum", "-c", "SHA256SUMS", cwd=snapshot)
        snapshot.chmod(0o700)
        for f in snapshot.iterdir():
            f.chmod(0o600)
        (self.cache / "agent-scan-index").rename(self.root / "old")
        src.write_text(
            '{"display":"local marker","sessionId":"b","timestamp":"2026-05-11T10:00:00Z"}\n'
        )
        self.run_local(scan, "--history", "refresh")
        output = self.run_local(
            scan,
            "--history",
            "search",
            "marker",
            "--include-snapshot",
            snapshot,
            "--kind",
            "request",
            "--json",
        )
        hits = [json.loads(line) for line in output.splitlines()]
        self.assertEqual(
            [(row["session"], row["indexes"]) for row in hits],
            [("b", ["local"]), ("a", [str(snapshot)])],
        )
        self.run_local("sha256sum", "-c", "SHA256SUMS", cwd=snapshot)
        self.assertFalse(list(self.dotfiles.rglob("history.jsonl")))

    def test_no_unpaired_history_database(self):
        index = self.cache / "agent-scan-index"
        index.mkdir()
        with closing(sqlite3.connect(index / "history.sqlite3")) as db:
            db.execute("create table t(v)")
        self.run_local(SCRIPT, success=False)
        self.assertFalse((self.home / ".local/state/gdrive-sync/last-success").exists())
        self.assertFalse((self.dotfiles.parent / "agent-cache").exists())
        self.assertFalse(list(self.root.glob("rclone-agent-cache.*")))

    def test_distinct_agent_directories(self):
        for name in ("claude", "copilot", "codex"):
            folder = self.cache / name
            if folder.is_symlink():
                folder.unlink()
                folder.mkdir()
            (folder / "report.md").write_text(name)
        self.run_local(SCRIPT)
        for name in ("claude", "copilot", "codex"):
            self.assertEqual((self.restore(name) / "report.md").read_text(), name)

    def test_empty_cache_without_identity_still_backs_up_dotfiles(self):
        self.identity.unlink()
        (self.home / ".config/settings").write_text("regular")
        self.run_local(SCRIPT)
        self.assertEqual((self.dotfiles / ".config/settings").read_text(), "regular")
        self.assertFalse((self.dotfiles.parent / "agent-cache").exists())

    def test_no_plaintext_fallback_without_identity(self):
        (self.cache / "copilot/report.md").write_text("private-contents")
        self.identity.unlink()
        self.run_local(SCRIPT, success=False)
        self.assertFalse((self.home / ".local/state/gdrive-sync/last-success").exists())
        self.assertFalse(list(self.remote.rglob("report.md")))
