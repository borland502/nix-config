"""Search retained agent history without scanning the original files on each lookup."""

import argparse
import datetime as dt
import hashlib
import json
import os
import re
import sqlite3
import stat
import sys
import time
from collections import Counter, defaultdict
from contextlib import closing
from pathlib import Path

from agent_tools.event_index import index_path
from agent_tools.paths import agent_homes, log_roots
from cache_scan import native_paths

HOME = Path.home()
DIRECTORY = index_path().parent
DB = DIRECTORY / "history.sqlite3"
KEY = DIRECTORY / "history.key"
VERSION = 1
KINDS = (
    "request",
    "command",
    "input",
    "message",
    "answer",
    "edit",
    "document",
    "script",
    "log",
    "file",
)
AGENTS = ("codex", "claude", "copilot")
SKIP = {".git", "node_modules", ".venv", "__pycache__", "site-packages"}
SCHEMA = """
CREATE TABLE sources(id INTEGER PRIMARY KEY, path TEXT NOT NULL UNIQUE, source_type TEXT NOT NULL,
  signature TEXT NOT NULL);
CREATE TABLE sessions(id INTEGER PRIMARY KEY, agent TEXT NOT NULL, session TEXT NOT NULL,
  UNIQUE(session,agent));
CREATE TABLE records(id INTEGER PRIMARY KEY, identity BLOB NOT NULL UNIQUE,
  stamp REAL NOT NULL, kind TEXT NOT NULL, session_id INTEGER REFERENCES sessions, turn TEXT);
CREATE INDEX by_time ON records(stamp DESC,id DESC);
CREATE INDEX by_kind ON records(kind,stamp DESC,id DESC);
CREATE INDEX by_session ON records(session_id,stamp DESC,id DESC);
CREATE TABLE locations(source_id INTEGER NOT NULL REFERENCES sources ON DELETE CASCADE,
  line INTEGER NOT NULL, record_id INTEGER NOT NULL REFERENCES records ON DELETE CASCADE,
  byte_offset INTEGER, PRIMARY KEY(source_id,line,record_id)) WITHOUT ROWID;
CREATE INDEX by_record ON locations(record_id,source_id);
CREATE TABLE postings(token BLOB NOT NULL,record_id INTEGER NOT NULL REFERENCES records ON DELETE CASCADE,
  PRIMARY KEY(token,record_id)) WITHOUT ROWID;
CREATE INDEX by_post ON postings(record_id);
CREATE TABLE snapshot(id INTEGER PRIMARY KEY CHECK(id=1), key_check BLOB NOT NULL,
  refreshed REAL NOT NULL, parsed INTEGER NOT NULL, bad_lines INTEGER NOT NULL);
CREATE VIEW history AS
SELECT r.id,r.stamp,r.kind,u.agent,u.session,r.turn,s.path,l.line,l.byte_offset
FROM records r LEFT JOIN sessions u ON u.id=r.session_id
JOIN locations l ON l.record_id=r.id AND l.source_id=(
 SELECT min(source_id) FROM locations m WHERE m.record_id=r.id)
JOIN sources s ON s.id=l.source_id;
"""


def mac(key, text):
    return hashlib.blake2b(
        text.encode("utf-8", "replace"), key=key, digest_size=16
    ).digest()


def tokens(key, text):
    return {mac(key, "w:" + word) for word in re.findall(r"[^\W_]+", text.casefold())}


def stamp(v):
    try:
        if isinstance(v, (int, float)):
            value = v / 1000 if v > 10**11 else v
        else:
            value = dt.datetime.fromisoformat(
                v.removesuffix("Z") + "+00:00" if v.endswith("Z") else v
            ).timestamp()
        if 0 < value < 253402300800:
            return value
    except (ValueError, TypeError, OverflowError, AttributeError):
        pass
    return None


def files(root):
    def fail(err):
        raise err

    for parent, dirs, names in os.walk(root, onerror=fail):
        here = Path(parent)
        dirs[:] = [
            n
            for n in dirs
            if n not in SKIP and n != "agent-capture" and not (here / n).is_symlink()
        ]
        for name in names:
            p = here / name
            if not p.is_symlink():
                yield p


def discover(roots):
    result = {}
    for root in roots:
        for p in files(root):
            if p.relative_to(root).parts[0] != "agent-capture":
                result[p] = "artifact"
    for p, agent in native_paths(HOME):
        if not p.is_symlink():
            source_type = (
                agent + "-input"
                if p.name == "history.jsonl" and agent in ("claude", "codex")
                else agent
            )
            result[p.resolve()] = source_type
    for agent in ("claude", "codex"):
        for base in agent_homes(agent, HOME):
            p = base / "history.jsonl"
            if p.is_file() and not p.is_symlink():
                result[p.resolve()] = agent + "-input"
    if not roots and not result:
        raise RuntimeError(
            "No cache or transcript roots available. Existing snapshot preserved."
        )
    return result


def file_kind(p):
    name = p.name.lower().removesuffix(".zst")
    suffix = Path(name).suffix
    if (
        suffix in (".md", ".mdx", ".rst")
        or "handoff" in name
        or name.startswith("phase")
    ):
        return "document"
    if suffix in (
        ".sh",
        ".py",
        ".go",
        ".sql",
        ".ts",
        ".jq",
        ".graphql",
        ".js",
        ".mjs",
        ".cjs",
        ".nix",
        ".zsh",
        ".bash",
        ".rb",
        ".pl",
        ".awk",
        ".lua",
    ):
        return "script"
    if suffix in (".log", ".cmd", ".out", ".err"):
        return "log"
    return "file"


def text_only(v):
    if isinstance(v, str):
        return v
    if isinstance(v, list):
        return " ".join(
            part["text"]
            for part in v
            if isinstance(part, dict) and isinstance(part.get("text"), str)
        )
    return ""


def objects(p, agent, counts):
    offset = 0
    chain = hashlib.sha256()
    with p.open("rb") as f:
        for line, raw in enumerate(f, 1):
            pos = offset
            offset += len(raw)
            if agent.endswith("-input"):
                chain.update(raw.rstrip(b"\r\n"))
            try:
                r = json.loads(raw)
            except (ValueError, UnicodeError):
                counts["bad"] += 1
                continue
            if not isinstance(r, dict):
                continue
            t = stamp(r.get("timestamp", r.get("ts")))
            identity = chain.hexdigest() if agent.endswith("-input") else str(line)
            yield (line, pos, t, identity, r)


def edited_paths(name, args):
    if name in ("Edit", "Write", "MultiEdit", "edit", "create", "write") and isinstance(
        args, dict
    ):
        return args.get("file_path") or args.get("path") or ""
    if name == "apply_patch":
        patch = (
            args.get("input", args.get("patch", "")) if isinstance(args, dict) else args
        )
        if isinstance(patch, str):
            return " ".join(
                re.findall(
                    r"^\*\*\* (?:Update File|Add File|Delete File|Move to): (.+)$",
                    patch,
                    re.MULTILINE,
                )
            )
    return ""


def assistant_rows(p, agent, items):
    """Join only explicitly successful edits to their original paths."""
    calls = {}
    turns = {}
    for line, pos, t, fallback, r in items:
        event = r.get("type")
        if agent == "copilot":
            d = r.get("data")
            if (
                not isinstance(d, dict)
                or d.get("parentAgentTaskId")
                or d.get("parentToolCallId")
            ):
                continue
            sid = p.parent.name
            ident = r.get("id") or d.get("messageId") or fallback
            turn = d.get("interactionId") or d.get("turnId")
            t = t or stamp(d.get("timestamp"))
            call = d.get("toolCallId")
            if event == "tool.execution_start" and call:
                paths = edited_paths(d.get("toolName"), d.get("arguments"))
                if paths:
                    calls[call] = paths
                continue
            if event == "tool.execution_complete" and call in calls:
                text = calls.pop(call)
                if d.get("success") is not True:
                    continue
                kind = "edit"
            elif event == "user.message" and d.get("source") in (None, "", "user"):
                text = text_only(d.get("content"))
                kind = "request"
            elif (
                event == "assistant.message"
                and not d.get("toolRequests")
                and d.get("phase") in (None, "final_answer")
            ):
                text = text_only(d.get("content"))
                kind = "answer"
            else:
                continue
        else:
            # Progress and metadata events can connect a reply to its parent.
            parent = turns.get(r.get("parentUuid"))
            if parent and r.get("uuid") and not r.get("isSidechain"):
                turns[r["uuid"]] = parent
            if any(
                r.get(k)
                for k in (
                    "isMeta",
                    "isSidechain",
                    "isCompactSummary",
                    "isApiErrorMessage",
                )
            ):
                continue
            msg = r.get("message")
            if not isinstance(msg, dict):
                continue
            parts = msg.get("content")
            blocks = (
                [v for v in parts if isinstance(v, dict)]
                if isinstance(parts, list)
                else []
            )
            sid = r.get("sessionId") or p.stem
            ident = r.get("uuid") or fallback
            turn = parent
            if event == "assistant":
                for part in blocks:
                    if part.get("type") == "tool_use" and part.get("id"):
                        paths = edited_paths(part.get("name"), part.get("input"))
                        if paths:
                            calls[part["id"]] = paths
                if turn:
                    turns[ident] = turn
                if msg.get("stop_reason") not in ("end_turn", "stop_sequence") or any(
                    b.get("type") == "tool_use" for b in blocks
                ):
                    continue
                text = text_only(parts)
                kind = "answer"
            elif event == "user":
                results = [v for v in blocks if v.get("type") == "tool_result"]
                if results:
                    text = " ".join(
                        calls.pop(v.get("tool_use_id"), "")
                        for v in results
                        if not v.get("is_error")
                    )
                    kind = "edit"
                else:
                    text = text_only(parts)
                    if text.lstrip().startswith(
                        (
                            "<system-reminder",
                            "<local-command",
                            "<task-notification",
                            "<command-name",
                            "<teammate-message",
                        )
                    ):
                        continue
                    kind = "message"
                    turn = ident
                if turn:
                    turns[ident] = turn
            else:
                continue
        yield line, pos, t, kind, sid, turn, ident, text


def codex_rows(p, items):
    sid = p.stem
    child = False
    fallback = []
    completed = defaultdict(Counter)
    for line, pos, t, seq, r in items:
        d = r.get("payload")
        if not isinstance(d, dict):
            continue
        if r.get("type") == "session_meta":
            sid = d.get("id") or d.get("session_id") or sid
            src = d.get("source")
            child = (isinstance(src, dict) and "subagent" in src) or src == "subagent"
            continue
        if child or (d.get("thread_id") and d["thread_id"] != sid):
            continue
        turn = d.get("turn_id")
        if r.get("type") == "response_item" and d.get("type") == "message":
            text = text_only(d.get("content"))
            if d.get("role") == "user" and not re.match(
                r"# AGENTS\.md\b|<(?:environment_context|user_instructions|turn_aborted|"
                r"user_shell_command|subagent_notification|recommended_plugins|"
                r"codex_internal_context)(?=[\s/>])",
                text.lstrip(),
            ):
                kind = "request"
            elif d.get("role") == "assistant" and d.get("phase") == "final_answer":
                kind = "answer"
            else:
                continue
            fallback.append((line, pos, t, kind, sid, turn, d.get("id") or seq, text))
            continue
        if r.get("type") != "event_msg" or d.get("type") != "item_completed":
            continue
        i = d.get("item")
        if not isinstance(i, dict):
            continue
        ident = i.get("id") or i.get("client_id") or seq
        if i.get("type") == "UserMessage":
            kind = "request"
            text = text_only(i.get("content"))
        elif i.get("type") == "AgentMessage" and i.get("phase") == "final_answer":
            kind = "answer"
            text = text_only(i.get("content"))
        elif i.get("type") == "FileChange" and str(i.get("status")).lower() in (
            "completed",
            "success",
            "succeeded",
        ):
            kind = "edit"
            changes = i.get("changes")
            if isinstance(changes, dict):
                text = " ".join(changes)
            elif isinstance(changes, list):
                text = " ".join(
                    str(c.get("path", "")) for c in changes if isinstance(c, dict)
                )
            else:
                continue
        else:
            continue
        if t and text.strip() and kind != "edit":
            completed[sid, kind, text.strip()][turn] += 1
        yield line, pos, t, kind, sid, turn, ident, text

    # Match each completed message at most once. Reserve exact turn matches
    # before pairing older response items that have no turn ID.
    for row in sorted(fallback, key=lambda row: row[5] is None):
        _, _, t, kind, sid, turn, _, text = row
        if not t or not text.strip():
            continue
        # Ignore empty placeholders for matching only. Keep the original row
        # and its searchable image marker when there is no accompanying text.
        compare = text.strip()
        if kind == "request":
            compare = (
                re.sub(r"<image name=[^>]*>\s*</image>", "", text).strip() or compare
            )
        turns = completed.get((sid, kind, compare))
        if not turns or (turn is not None and turn not in turns and None not in turns):
            yield row
            continue
        if turn is None:
            match = next(iter(turns))
        else:
            match = turn if turn in turns else None
        turns[match] -= 1
        if not turns[match]:
            del turns[match]


def rows(p, source_type, counts):
    if source_type == "artifact":
        rel = next(
            (
                str(p.relative_to(root))
                for root in counts["roots"]
                if p.is_relative_to(root)
            ),
            str(p),
        )
        match = re.fullmatch(
            r"session_([A-Za-z0-9_-]+)(?:\.\w+)?\.log(?:\.zst)?", p.name
        )
        yield (
            0,
            None,
            p.stat().st_mtime,
            file_kind(p),
            "cache",
            match[1] if match else "",
            None,
            str(p),
            rel,
        )
        return
    agent = source_type.split("-")[0]
    items = objects(p, source_type, counts)
    if source_type.endswith("-input"):

        def inputs():
            for line, pos, t, identity, r in items:
                sid = r.get("sessionId") or r.get("session_id") or ""
                text = text_only(
                    r.get("display") if agent == "claude" else r.get("text")
                )
                kind = "request" if agent == "claude" else "input"
                yield line, pos, t, kind, sid, None, identity, text

        events = inputs()
    elif agent == "codex":
        events = codex_rows(p, items)
    else:
        events = assistant_rows(p, agent, items)
    for line, pos, t, kind, sid, turn, ident, text in events:
        if not t or not isinstance(text, str) or not text.strip():
            continue
        if kind in ("request", "message") and re.match(
            r"^/[\w:-]+(?:\s|$)", text.lstrip()
        ):
            kind = "command"
        yield (
            line,
            pos,
            t,
            kind,
            agent,
            str(sid),
            str(turn) if turn else None,
            str(ident),
            text,
        )


def signature(p, source_type):
    s = p.stat(follow_symlinks=False)
    if not stat.S_ISREG(s.st_mode):
        raise RuntimeError("Source is not a regular file")
    version = (
        "session-v2:" if p.name.startswith("session_") and ".log" in p.name else ""
    )
    if p.suffix == ".jsonl":
        version = "messages-v6:" if source_type == "codex" else "messages-v4:"
    return version + str((s.st_dev, s.st_ino, s.st_mtime_ns, s.st_ctime_ns, s.st_size))


def read_key(create):
    if create and not KEY.exists() and not DB.exists():
        with KEY.open("xb") as f:
            f.write(os.urandom(32))
    return private_key(KEY)


def private_key(file):
    if file.is_symlink() or not file.is_file() or file.stat().st_mode & 0o077:
        raise RuntimeError(f"Check permissions on {file}")
    key = file.read_bytes()
    if len(key) != 32:
        raise RuntimeError("Missing or invalid search key")
    return key


def check(db, key):
    if db.execute("PRAGMA user_version").fetchone()[0] != VERSION:
        raise RuntimeError("Unknown history schema")
    row = db.execute("SELECT key_check FROM snapshot WHERE id=1").fetchone()
    if row and row[0] != mac(key, "check"):
        raise RuntimeError("Search key mismatch")


def refresh():
    started = time.perf_counter()
    DIRECTORY.mkdir(mode=0o700, parents=True, exist_ok=True)
    if DIRECTORY.is_symlink() or DB.is_symlink() or DIRECTORY.stat().st_mode & 0o077:
        raise RuntimeError("The index requires a private directory and regular file")
    key = read_key(True)
    with closing(sqlite3.connect(DB)) as db:
        db.execute("PRAGMA foreign_keys=ON")
        db.execute("PRAGMA temp_store=MEMORY")
        db.execute("PRAGMA cache_size=-131072")
        if (
            not db.execute("PRAGMA user_version").fetchone()[0]
            and not db.execute("SELECT name FROM sqlite_master").fetchone()
        ):
            db.executescript(
                "BEGIN;\n" + SCHEMA + f"\nPRAGMA user_version={VERSION}; COMMIT;"
            )
        check(db, key)
        db.execute("BEGIN IMMEDIATE")
        db.execute("""CREATE INDEX IF NOT EXISTS by_answer ON records(session_id, turn, stamp, id)
                      WHERE kind='answer' AND turn IS NOT NULL""")
        db.execute("""CREATE TABLE IF NOT EXISTS text_checks(
            record_id INTEGER PRIMARY KEY REFERENCES records ON DELETE CASCADE,
            fingerprint BLOB NOT NULL)""")
        known = {
            p: (source, typ, sig)
            for source, p, typ, sig in db.execute("SELECT * FROM sources")
        }
        sessions = {
            (agent, s): i for i, agent, s in db.execute("SELECT * FROM sessions")
        }
        counts = {"roots": log_roots(HOME), "bad": 0}
        candidates = discover(counts["roots"])
        parsed = unchanged = unstable = 0
        for p, typ in candidates.items():
            name = str(p)
            old = known.pop(name, None)
            try:
                sig = signature(p, typ)
                if old and old[1:] == (typ, sig):
                    unchanged += 1
                    continue
                docs = list(rows(p, typ, counts))
                if typ != "artifact" and signature(p, typ) != sig:
                    unstable += 1
                    continue
            except FileNotFoundError:
                unstable += 1
                continue
            if old:
                db.execute("DELETE FROM sources WHERE id=?", (old[0],))
            source = db.execute(
                "INSERT INTO sources(path,source_type,signature) VALUES(?,?,?)",
                (name, typ, sig),
            ).lastrowid
            parsed += 1
            for line, offset, t, kind, agent, sid, turn, identity, text in docs:
                sk = None
                if sid:
                    if (agent, sid) not in sessions:
                        sessions[agent, sid] = db.execute(
                            "INSERT INTO sessions(agent,session) VALUES(?,?)",
                            (agent, sid),
                        ).lastrowid
                    sk = sessions[agent, sid]
                ident = mac(
                    key,
                    json.dumps(
                        [agent, sid, kind, identity, t, turn, mac(key, text).hex()]
                    ),
                )
                cursor = db.execute(
                    "INSERT OR IGNORE INTO records(identity,stamp,kind,session_id,turn) VALUES(?,?,?,?,?)",
                    (ident, t, kind, sk, turn),
                )
                if cursor.rowcount:
                    rid = cursor.lastrowid
                    db.executemany(
                        "INSERT INTO postings VALUES(?,?)",
                        ((word, rid) for word in tokens(key, text)),
                    )
                else:
                    rid = db.execute(
                        "SELECT id FROM records WHERE identity=?", (ident,)
                    ).fetchone()[0]
                if line:
                    db.execute(
                        "INSERT OR IGNORE INTO text_checks VALUES(?,?)",
                        (rid, mac(key, text)),
                    )
                db.execute(
                    "INSERT INTO locations VALUES(?,?,?,?)", (source, line, rid, offset)
                )
        db.executemany(
            "DELETE FROM sources WHERE id=?", [(v[0],) for v in known.values()]
        )
        if known or parsed:
            db.execute(
                "DELETE FROM records WHERE NOT EXISTS (SELECT 1 FROM locations WHERE record_id=records.id)"
            )
            db.execute(
                "DELETE FROM sessions WHERE id NOT IN (SELECT DISTINCT session_id FROM records WHERE session_id IS NOT NULL)"
            )
            # Native Claude messages cover sessions missing from typed history.
            db.execute("""WITH typed AS MATERIALIZED (
                SELECT DISTINCT session_id FROM records r JOIN locations l ON l.record_id=r.id
                JOIN sources s ON s.id=l.source_id WHERE s.source_type='claude-input' AND r.kind='request' AND session_id IS NOT NULL
            )
            UPDATE records SET kind=CASE WHEN session_id IN typed THEN 'message' ELSE 'request' END
            WHERE kind IN ('message','request') AND id IN (
                SELECT record_id FROM locations l JOIN sources s ON s.id=l.source_id WHERE s.source_type='claude'
            )""")
        db.execute(
            "INSERT OR REPLACE INTO snapshot VALUES(1,?,?,?,?)",
            (mac(key, "check"), time.time(), parsed, counts["bad"]),
        )
        db.commit()
        print(
            f"parsed={parsed} reused={unchanged} removed={len(known)} changed_during_read={unstable} malformed_candidates={counts['bad']} seconds={time.perf_counter() - started:.3f}"
        )


def bounds(args):
    if args.on:
        begin = dt.date.fromisoformat(args.on)
        end = begin + dt.timedelta(days=1)
    elif args.year:
        begin = dt.date(args.year, 1, 1)
        end = dt.date(args.year + 1, 1, 1)
    else:
        return None
    return tuple(
        dt.datetime.combine(day, dt.time()).timestamp() for day in (begin, end)
    )


def preview(db, key, record):
    """Validate the selected message even if the transcript has grown."""
    if record["kind"] not in ("request", "command", "message", "answer", "input"):
        return None
    sql = """SELECT path,fingerprint,source_type,byte_offset
             FROM locations l JOIN sources s ON s.id=l.source_id
             JOIN text_checks c ON c.record_id=l.record_id WHERE l.record_id=?"""
    for name, fingerprint, typ, pos in db.execute(sql, (record["id"],)):
        p = Path(name)
        try:
            if not stat.S_ISREG(p.stat(follow_symlinks=False).st_mode):
                continue
            with p.open("rb") as f:
                f.seek(pos)
                r = json.loads(f.readline())
            if not isinstance(r, dict):
                continue
            if typ == "claude-input":
                text = r.get("display")
            elif typ == "codex-input":
                text = r.get("text")
            elif typ == "claude":
                text = r["message"]["content"]
            elif typ == "copilot":
                text = r["data"]["content"]
            elif typ == "codex":
                text = r["payload"].get("item", r["payload"])["content"]
            else:
                continue
            text = text_only(text)
            if mac(key, text) != fingerprint:
                continue
            short = " ".join(text.split())
            short = "".join(c for c in short if c.isprintable())
            return short[:179] + "…" if len(short) > 180 else short
        except (OSError, ValueError, KeyError, TypeError, RuntimeError):
            continue
    return "[source changed or unavailable]"


def search_filters(key, args):
    where = []
    if args.with_answer:
        if args.kind not in (None, "request", "message"):
            raise ValueError("--with-answer requires a request or native message")
        args.kind = args.kind or "request"
    params = []
    words = sorted(tokens(key, " ".join(args.words)))
    if args.words and not words:
        raise ValueError("Supply at least one word")
    if len(words) > 50:
        raise ValueError("Use at most 50 distinct search terms")
    if words:
        where.append(
            "r.id IN ("
            + " INTERSECT ".join(
                ["SELECT record_id FROM postings WHERE token=?"] * len(words)
            )
            + ")"
        )
        params.extend(words)
    if args.kind:
        where.append("r.kind=?")
        params.append(args.kind)
    dates = bounds(args)
    if dates:
        where.append("r.stamp>=? AND r.stamp<?")
        params.extend(dates)
    if args.session or args.agent:
        filters = []
        if args.session:
            filters.append("session>=? AND session<?")
            params.extend((args.session, args.session + chr(0x10FFFF)))
        if args.agent:
            filters.append("agent=?")
            params.append(args.agent)
        where.append(
            "r.session_id IN (SELECT id FROM sessions WHERE "
            + " AND ".join(filters)
            + ")"
        )
    clause = " WHERE " + " AND ".join(where) if where else ""
    return clause, params


def collect_matches(db, key, args, origin, found):
    clause, params = search_filters(key, args)
    if args.count:
        for (identity,) in db.execute(
            "SELECT r.identity FROM records r" + clause, params
        ):
            found[key, identity] = None
        return
    if not 1 <= args.limit <= 1000:
        raise ValueError("Choose a limit from 1 to 1000")
    order = "ASC" if args.oldest else "DESC"
    sql = (
        """WITH hits AS MATERIALIZED (
    SELECT r.id, r.identity FROM records r"""
        + clause
        + f""" ORDER BY r.stamp {order},r.id {order} LIMIT ?)
    SELECT h.*,hits.identity FROM hits CROSS JOIN history h ON h.id=hits.id ORDER BY h.stamp {order},h.id {order}"""
    )

    def describe(row):
        value = dict(row)
        value.pop("identity", None)
        if args.include_snapshot:
            value["indexes"] = [origin]
        value["date"] = dt.datetime.fromtimestamp(value["stamp"]).isoformat(
            timespec="seconds"
        )
        if args.preview:
            # Paths recorded on another host are not safe local file references.
            value["preview"] = (
                preview(db, key, value)
                if origin == "local"
                else "[restored index only]"
            )
        return value

    for row in db.execute(sql, params + [args.limit]):
        value = describe(row)
        if args.with_answer:
            answer = None
            if row["turn"]:
                answer = db.execute(
                    """SELECT h.* FROM history h WHERE h.id=(
                    SELECT a.id FROM records q JOIN records a ON a.session_id=q.session_id AND a.turn=q.turn
                    WHERE q.id=? AND a.kind='answer' AND a.turn IS NOT NULL AND a.stamp>=q.stamp
                    ORDER BY a.stamp,a.id LIMIT 1)""",
                    (row["id"],),
                ).fetchone()
            value["answer"] = describe(answer) if answer else None
        # Identities include a keyed text fingerprint. Independent keys cannot
        # prove equality, even if the path, timestamp and session all match.
        previous = found.setdefault((key, row["identity"]), value)
        if previous is not value:
            previous["indexes"].append(origin)
            if value.get("answer") and not previous.get("answer"):
                previous["answer"] = value["answer"]


def search(db, key, args):
    if args.count and not args.include_snapshot:
        clause, params = search_filters(key, args)
        print(
            db.execute("SELECT count(*) FROM records r" + clause, params).fetchone()[0]
        )
        return

    # The top N from each index suffice for a global limit of N. Open one
    # restored database at a time and validate every input before printing.
    found = {}
    collect_matches(db, key, args, "local", found)
    visited = {DB.resolve()}
    for folder in args.include_snapshot:
        folder = folder.expanduser().absolute()
        source = folder / DB.name
        if source.resolve() in visited:
            continue
        visited.add(source.resolve())
        if (
            folder.is_symlink()
            or source.is_symlink()
            or not source.is_file()
            or (folder.stat().st_mode | source.stat().st_mode) & 0o077
        ):
            raise RuntimeError(
                f"Expected a private snapshot directory and database in {folder}"
            )
        if any(Path(str(source) + suffix).exists() for suffix in ("-wal", "-journal")):
            raise RuntimeError(f"Use a closed SQLite snapshot in {folder}")
        other_key = private_key(folder / KEY.name)
        with closing(
            sqlite3.connect(source.as_uri() + "?mode=ro&immutable=1", uri=True)
        ) as other:
            other.row_factory = sqlite3.Row
            other.execute("PRAGMA trusted_schema=OFF")
            check(other, other_key)
            if not other.execute("SELECT 1 FROM snapshot WHERE id=1").fetchone():
                raise RuntimeError(f"Missing completed snapshot in {folder}")
            collect_matches(other, other_key, args, str(folder), found)

    if args.count:
        print(len(found))
        return
    ordered = sorted(
        found.values(),
        key=lambda hit: (hit["stamp"], hit["id"]),
        reverse=not args.oldest,
    )
    for value in ordered[: args.limit]:
        if args.json:
            print(json.dumps(value))
            continue
        for result in (value, value.get("answer")):
            if not result:
                continue
            locator = result["path"] + (
                ":" + str(result["line"]) if result["line"] else ""
            )
            print(
                *(
                    ["[" + ", ".join(result["indexes"]) + "]"]
                    if args.include_snapshot
                    else []
                ),
                result["date"],
                result["kind"],
                result["agent"] or "-",
                result["session"] or "-",
                locator.replace(str(HOME.resolve()) + "/", "~/", 1)
                if locator.startswith(str(HOME.resolve()) + "/")
                else locator,
            )
            if result.get("preview"):
                print("  " + result["preview"])


def main():
    os.umask(0o077)
    ap = argparse.ArgumentParser(prog="cache-scan --history", description=__doc__)
    sub = ap.add_subparsers(dest="command", required=True)
    sub.add_parser(
        "refresh", help="Update from all retained sources without a time cutoff"
    )
    parser = sub.add_parser(
        "search", help="Match all words, newest first. No lookback limit."
    )
    parser.add_argument(
        "words",
        nargs="*",
        help="Exact, case-insensitive words. Punctuation separates words.",
    )
    parser.add_argument(
        "--include-snapshot",
        action="append",
        default=[],
        type=Path,
        metavar="DIR",
        help="Also search a restored history.sqlite3 and history.key pair read-only. Repeat for more snapshots.",
    )
    parser.add_argument("--session", help="Session ID or prefix")
    parser.add_argument("--kind", choices=KINDS)
    parser.add_argument("--agent", choices=AGENTS + ("cache",))
    parser.add_argument("--limit", type=int, default=10)
    parser.add_argument(
        "--json",
        action="store_true",
        help="JSON Lines with byte offsets and original line numbers",
    )
    parser.add_argument("--count", action="store_true")
    parser.add_argument(
        "--oldest", action="store_true", help="Order results from oldest to newest"
    )
    parser.add_argument(
        "--with-answer",
        action="store_true",
        help="Include the next recorded final answer within the same session and turn for each request",
    )
    parser.add_argument(
        "--preview",
        action="store_true",
        help="Read up to 180 characters of private message text from each matching source",
    )
    summary = sub.add_parser("stats", help="Show snapshot date and record coverage")
    for cmd in (parser, summary):
        dates = cmd.add_mutually_exclusive_group()
        dates.add_argument("--year", type=int)
        dates.add_argument("--on", metavar="YYYY-MM-DD", help="Local calendar date")
    args = ap.parse_args()
    if args.command == "refresh":
        return refresh()
    key = read_key(False)
    with closing(sqlite3.connect(DB.as_uri() + "?mode=ro", uri=True)) as db:
        db.row_factory = sqlite3.Row
        check(db, key)
        if args.command == "stats":
            when = db.execute("SELECT refreshed FROM snapshot WHERE id=1").fetchone()
            if not when:
                raise RuntimeError("Run refresh first")
            print(
                "Refreshed",
                dt.datetime.fromtimestamp(when[0]).isoformat(timespec="seconds"),
            )
            dates = bounds(args)
            where = " WHERE stamp>=? AND stamp<?" if dates else ""
            for row in db.execute(
                "SELECT kind,count(*),date(min(stamp),'unixepoch','localtime'),date(max(stamp),'unixepoch','localtime') FROM records"
                + where
                + " GROUP BY kind",
                dates or (),
            ):
                print(*row)
        else:
            search(db, key, args)


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, RuntimeError, sqlite3.Error) as err:
        sys.exit(str(err))
