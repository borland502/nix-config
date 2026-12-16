"""Disposable metadata index. Source files remain authoritative for evidence."""

import os
import sqlite3
import sys
from pathlib import Path

from .artifacts import private_directory
from .events import category

SCHEMA = 2


def index_path(home=None):
    home = Path.home() if home is None else Path(home)
    return (
        Path(os.environ.get("XDG_CACHE_HOME") or home / ".cache")
        / "agent-scan-index"
        / "scan.sqlite3"
    )


class EventIndex:
    def __init__(self, home=None):
        self.path = index_path(home)
        self.db = None
        self.warned = False
        self.parsed_sources = self.cache_hits = 0
        self.skipped_sources = self.replayed_sources = 0
        self.cutoff = float("-inf")
        self.session = ""
        self.native_errors_only = False
        self.pending = []
        self.pending_rows = 0
        try:
            private_directory(self.path.parent)
            if self.path.is_symlink():
                raise OSError("symlinked index")
            fd = os.open(
                self.path, os.O_CREAT | os.O_RDWR | getattr(os, "O_NOFOLLOW", 0), 0o600
            )
            try:
                os.fchmod(fd, 0o600)
            finally:
                os.close(fd)
            self.db = sqlite3.connect(self.path, timeout=0.1)
            self.db.execute("PRAGMA foreign_keys=ON")
            version = self.db.execute("PRAGMA user_version").fetchone()[0]
            if version not in (0, SCHEMA):
                raise sqlite3.DatabaseError("unsupported index version")
            if version == 0:
                self.db.executescript("""
                CREATE TABLE IF NOT EXISTS event_sources (
                    path TEXT NOT NULL, parser TEXT NOT NULL, signature TEXT NOT NULL, event_count INTEGER NOT NULL,
                    PRIMARY KEY(path, parser));
                CREATE TABLE IF NOT EXISTS event_metadata (
                    path TEXT NOT NULL, parser TEXT NOT NULL, ordinal INTEGER NOT NULL,
                    timestamp REAL, session TEXT, agent TEXT, tool TEXT, kind TEXT,
                    origin TEXT, category TEXT, line INTEGER,
                    PRIMARY KEY(path, parser, ordinal),
                    FOREIGN KEY(path, parser) REFERENCES event_sources(path, parser) ON DELETE CASCADE);
                CREATE INDEX IF NOT EXISTS event_lookup ON event_metadata(timestamp, session, kind);
                PRAGMA user_version=2;
            """)
                self.db.commit()
            else:
                self.db.execute(
                    "SELECT path, parser, signature, event_count FROM event_sources LIMIT 0"
                )
                self.db.execute(
                    "SELECT timestamp, session, agent, tool, kind, origin, line FROM event_metadata LIMIT 0"
                )
        except (OSError, sqlite3.Error):
            self.warn()
            self.close()

    def warn(self):
        if not self.warned:
            print(
                "cache-scan: index unavailable; using fresh source evidence",
                file=sys.stderr,
            )
            self.warned = True

    def close(self):
        if self.db is not None:
            self.db.close()
            self.db = None

    def events(
        self, path, agent, parser, eligible=lambda e: True, *, namespace="native"
    ):
        key = str(path.resolve())
        stat = path.stat()
        signature = repr(
            (
                stat.st_dev,
                stat.st_ino,
                stat.st_size,
                stat.st_mtime_ns,
                stat.st_ctime_ns,
                agent,
            )
        )
        parser_key = namespace + ":" + agent
        hit = False
        if self.db is not None:
            try:
                # One statement gives validation and candidate selection the same
                # snapshot even if another scan replaces this source concurrently.
                rows = self.db.execute(
                    """WITH integrity AS (
                        SELECT count(*) AS actual,
                          coalesce(sum(CASE WHEN
                            typeof(timestamp) NOT IN ('real','integer') OR timestamp < -62135596800 OR timestamp >= 253402300800
                            OR typeof(session) != 'text' OR typeof(agent) != 'text' OR typeof(tool) != 'text'
                            OR typeof(kind) != 'text' OR typeof(origin) != 'text' OR typeof(line) != 'integer' OR line <= 0
                          THEN 1 ELSE 0 END), 0) AS invalid
                        FROM event_metadata WHERE path=? AND parser=?
                    )
                    SELECT s.signature, s.event_count, i.actual, i.invalid, e.timestamp, e.session
                    FROM event_sources AS s CROSS JOIN integrity AS i
                    LEFT JOIN event_metadata AS e ON e.path=s.path AND e.parser=s.parser
                      AND e.timestamp>=? AND instr(e.session, ?) > 0 AND (?=0 OR e.kind='error')
                    WHERE s.path=? AND s.parser=?""",
                    (
                        key,
                        parser_key,
                        self.cutoff,
                        self.session,
                        int(namespace == "native" and self.native_errors_only),
                        key,
                        parser_key,
                    ),
                ).fetchall()
                if rows:
                    saved_signature, expected, actual, invalid = rows[0][:4]
                    hit = (
                        saved_signature == signature
                        and expected == actual
                        and not invalid
                    )
                if hit:
                    if namespace == "native":
                        self.cache_hits += 1
                    if not any(
                        row[4] is not None and eligible(row[4:6]) for row in rows
                    ):
                        self.skipped_sources += 1
                        return []
                    self.replayed_sources += 1
            except sqlite3.Error:
                self.warn()
                self.close()
        events = list(parser(path, agent, True))
        if namespace == "native" and not hit:
            self.parsed_sources += 1
        if self.db is not None and not hit:
            try:
                metadata = [
                    (
                        key,
                        parser_key,
                        n,
                        e.timestamp,
                        e.session,
                        e.agent,
                        e.tool,
                        e.kind,
                        e.origin,
                        category(e.output)
                        if e.kind in ("error", "heuristic")
                        else None,
                        e.sources[0]["line"],
                    )
                    for n, e in enumerate(events)
                ]
                self.pending.append((key, parser_key, signature, metadata))
                self.pending_rows += len(metadata)
                if len(self.pending) >= 64 or self.pending_rows >= 1024:
                    self.flush()
            except (IndexError, KeyError):
                self.warn()
                self.close()
        return events

    def flush(self):
        """Write a bounded batch in a short transaction, never while parsing."""
        if self.db is None or not self.pending:
            return
        try:
            with self.db:
                for key, parser_key, signature, metadata in self.pending:
                    try:
                        stat = os.stat(key)
                    except OSError:
                        continue
                    agent = parser_key.split(":", 1)[1]
                    current = repr(
                        (
                            stat.st_dev,
                            stat.st_ino,
                            stat.st_size,
                            stat.st_mtime_ns,
                            stat.st_ctime_ns,
                            agent,
                        )
                    )
                    if current != signature:
                        continue
                    self.db.execute(
                        "DELETE FROM event_sources WHERE path=? AND parser=?",
                        (key, parser_key),
                    )
                    self.db.execute(
                        "INSERT INTO event_sources VALUES (?, ?, ?, ?)",
                        (key, parser_key, signature, len(metadata)),
                    )
                    self.db.executemany(
                        "INSERT INTO event_metadata VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                        metadata,
                    )
        except sqlite3.Error:
            self.warn()
            self.close()
        finally:
            self.pending.clear()
            self.pending_rows = 0

    def save(self):
        self.flush()
        if self.db is None:
            return
        try:
            paths = [
                row[0]
                for row in self.db.execute("SELECT DISTINCT path FROM event_sources")
            ]
            missing = []
            for path in paths:
                try:
                    os.stat(path)
                except FileNotFoundError:
                    missing.append((path,))
                except OSError:
                    pass
            with self.db:
                self.db.executemany("DELETE FROM event_sources WHERE path=?", missing)
        except sqlite3.Error:
            self.warn()
            self.close()

    def stats(self):
        return {
            "parsed_sources": self.parsed_sources,
            "cache_hits": self.cache_hits,
            "skipped_sources": self.skipped_sources,
            "replayed_sources": self.replayed_sources,
            "path": str(self.path),
        }
