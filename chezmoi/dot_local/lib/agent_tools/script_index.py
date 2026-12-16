"""Disposable script metadata; transactions never span filesystem reads."""

import sqlite3
from pathlib import Path


class ScriptIndex:
    def __init__(self, index):
        self.index = index
        self.db = index.db if index is not None else None
        self.pending = []
        if self.db is not None:
            try:
                with self.db:
                    self.db.execute("""CREATE TABLE IF NOT EXISTS script_artifacts (
                        path TEXT PRIMARY KEY, device INTEGER NOT NULL,
                        inode INTEGER NOT NULL, size INTEGER NOT NULL,
                        mtime_ns INTEGER NOT NULL, ctime_ns INTEGER NOT NULL,
                        digest BLOB NOT NULL, family TEXT NOT NULL,
                        suffix TEXT NOT NULL, mtime REAL NOT NULL
                    )""")
            except sqlite3.Error:
                self.fail()

    def fail(self):
        self.db = None
        self.pending.clear()
        self.index.warn()

    @staticmethod
    def signature(stat):
        return (
            stat.st_dev,
            stat.st_ino,
            stat.st_size,
            stat.st_mtime_ns,
            stat.st_ctime_ns,
        )

    def queue(self, operation):
        if self.db is not None:
            self.pending.append(operation)
            if len(self.pending) >= 64:
                self.flush()

    def get(self, path, stat, suffix, labels):
        if self.db is None:
            return None
        try:
            row = self.db.execute(
                "SELECT device, inode, size, mtime_ns, ctime_ns, digest, family, suffix "
                "FROM script_artifacts WHERE path = ?",
                (str(path),),
            ).fetchone()
            if (
                row
                and row[:5] == self.signature(stat)
                and isinstance(row[5], bytes)
                and len(row[5]) == 32
                and row[6] in labels
                and row[7] == suffix
            ):
                return row[5], row[6]
            if row:
                self.queue(("delete", str(path), row[:5]))
        except sqlite3.Error:
            self.fail()
        return None

    def put(self, path, stat, digest, family, suffix):
        self.queue(("put", path, stat, digest, family, suffix))

    def flush(self):
        if self.db is None or not self.pending:
            return
        try:
            # Recheck observations before writing; a later scan repairs changes
            # that race the directory walk or occur after this check.
            writes = []
            for entry in self.pending:
                if entry[0] == "put":
                    try:
                        if self.signature(entry[1].stat()) != self.signature(entry[2]):
                            continue
                    except OSError:
                        continue
                writes.append(entry)
            with self.db:
                for entry in writes:
                    if entry[0] == "delete":
                        self.db.execute(
                            "DELETE FROM script_artifacts WHERE path=? AND device=? AND inode=? "
                            "AND size=? AND mtime_ns=? AND ctime_ns=?",
                            (entry[1], *entry[2]),
                        )
                    else:
                        _, path, stat, digest, family, suffix = entry
                        self.db.execute(
                            "INSERT OR REPLACE INTO script_artifacts VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                            (
                                str(path),
                                *self.signature(stat),
                                digest,
                                family,
                                suffix,
                                stat.st_mtime,
                            ),
                        )
        except sqlite3.Error:
            self.fail()
        finally:
            self.pending.clear()

    def finish(self, roots, observed, complete):
        if self.db is None:
            return
        try:
            rows = self.db.execute(
                "SELECT path, device, inode, size, mtime_ns, ctime_ns FROM script_artifacts"
            ).fetchall()
            for value, *signature in rows:
                if value in observed:
                    continue
                path = Path(value)
                remove = complete and any(
                    path == root or root in path.parents for root in roots
                )
                if not remove:
                    try:
                        path.lstat()
                    except FileNotFoundError:
                        remove = True
                    except OSError:
                        pass
                if remove:
                    self.queue(("delete", value, signature))
            self.flush()
        except sqlite3.Error:
            self.fail()
