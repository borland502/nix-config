"""Native transcript discovery and time conversion for the cache readers."""

import datetime as dt
import os
from pathlib import Path

from .paths import agent_homes, capture_root


def unique(paths):
    seen = set()
    for path in paths:
        real = path.resolve()
        if real not in seen:
            seen.add(real)
            yield path


def codex_roots(home):
    return agent_homes("codex", home)


def capture_roots(home):
    cache = Path(os.environ.get("XDG_CACHE_HOME", home / ".cache"))
    roots = [capture_root(home)]
    if os.environ.get("CACHE_DIR"):
        roots.append(Path(os.environ["CACHE_DIR"]) / "agent-capture")
    roots.extend(
        cache / agent / "agent-capture" for agent in ("claude", "copilot", "codex")
    )
    return list(unique(root for root in roots if root.is_dir()))


def native_paths(home):
    paths = []
    for root in codex_roots(home):
        for folder in ("sessions", "archived_sessions"):
            paths.extend((p, "codex") for p in (root / folder).rglob("*.jsonl"))
    for root in agent_homes("claude", home):
        paths.extend((p, "claude") for p in (root / "projects").rglob("*.jsonl"))
    for root in agent_homes("copilot", home):
        paths.extend(
            (p, "copilot") for p in (root / "session-state").glob("*/events.jsonl")
        )
    for root in capture_roots(home):
        for agent in ("codex", "claude", "copilot"):
            pattern = "events.jsonl" if agent == "copilot" else "*.jsonl"
            paths.extend((p, agent) for p in (root / "capture" / agent).rglob(pattern))
    seen = set()
    for path, agent in paths:
        real = path.resolve()
        if real not in seen:
            seen.add(real)
            yield path, agent


def _seconds(value, *, history):
    if isinstance(value, (int, float)):
        if not history:
            value = float(value)
        return value / 1000 if value > 10**11 else value
    # Keep the scanner's legacy normalization and history's suffix-only rule.
    if history:
        text = value.removesuffix("Z") + "+00:00" if value.endswith("Z") else value
    else:
        text = value.replace("Z", "+00:00")
    return dt.datetime.fromisoformat(text).timestamp()


def timestamp(value, fallback):
    """A scanner event without a parseable time takes its file's mtime."""
    try:
        return _seconds(value, history=False)
    except (ValueError, TypeError, AttributeError):
        return fallback


def stamp(v):
    """History skips records with missing or out-of-range timestamps."""
    try:
        value = _seconds(v, history=True)
        if 0 < value < 253402300800:
            return value
    except (ValueError, TypeError, OverflowError, AttributeError):
        pass
    return None
