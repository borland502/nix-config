"""Discovery and timestamp contracts of the independent cache readers."""

import importlib
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

LIB = Path(__file__).resolve().parents[1] / "chezmoi/dot_local/lib"
sys.path.insert(0, str(LIB))
history = importlib.import_module("cache_history")
scan = importlib.import_module("cache_scan")


class TranscriptTests(unittest.TestCase):
    def test_configured_default_archived_and_mirrored_sources(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        home = Path(tmp.name).resolve()
        env = {
            "HOME": str(home),
            "XDG_CONFIG_HOME": str(home / "config"),
            "XDG_CACHE_HOME": str(home / "cache"),
            "CACHE_DIR": str(home / "shared"),
            "AGENT_CACHE_CAPTURE_ROOT": str(home / "mirror"),
            "CODEX_HOME": str(home / "custom"),
        }
        sources = {
            "custom/sessions/year/new.jsonl": "codex",
            "config/codex/archived_sessions/old.jsonl": "codex",
            ".claude/projects/demo/session.jsonl": "claude",
            "config/copilot/session-state/id/events.jsonl": "copilot",
            "mirror/capture/copilot/copied/id/events.jsonl": "copilot",
            "shared/agent-capture/capture/claude/history.jsonl": "claude",
            "cache/claude/agent-capture/capture/codex/saved.jsonl": "codex",
        }
        inputs = {
            "custom/history.jsonl": "codex-input",
            ".claude/history.jsonl": "claude-input",
        }
        ignored = [
            "config/copilot/session-state/id/child/events.jsonl",
            "mirror/capture/copilot/copied/id/other.jsonl",
            "mirror/events/claude/id/events.jsonl",
        ]
        for name in [*sources, *inputs, *ignored]:
            file = home / name
            file.parent.mkdir(parents=True, exist_ok=True)
            file.touch()
        link = home / "custom/sessions/linked.jsonl"
        (home / "target.jsonl").touch()
        link.symlink_to(home / "target.jsonl")
        (home / ".codex").symlink_to(home / "custom")
        (home / "cache/copilot").symlink_to(home / "cache/claude")
        with (
            mock.patch.dict(os.environ, env, clear=True),
            mock.patch.object(history, "HOME", home),
        ):
            expected = {home / p: agent for p, agent in sources.items()}
            expected[link] = "codex"
            self.assertCountEqual(scan.native_paths(home), expected.items())
            self.assertCountEqual(history.native_paths(home), expected.items())
            del expected[link]  # History excludes symlinked transcript files.
            expected[home / "shared/agent-capture/capture/claude/history.jsonl"] = (
                "claude-input"
            )
            expected.update({home / p: agent for p, agent in inputs.items()})
            self.assertEqual(history.discover([]), expected)

    def test_history_can_discover_sources_without_importing_the_scanner(self):
        with mock.patch.dict(sys.modules, {"cache_scan": None}):
            sys.modules.pop("cache_history", None)
            try:
                reader = importlib.import_module("cache_history")
            except ImportError as exc:
                self.fail(f"history still depends on the CLI scanner: {exc}")
            with (
                tempfile.TemporaryDirectory() as tmp,
                mock.patch.dict(os.environ, {}, clear=True),
            ):
                home = Path(tmp)
                archived = home / ".codex/archived_sessions/old.jsonl"
                archived.parent.mkdir(parents=True)
                archived.touch()
                self.assertEqual(
                    list(reader.native_paths(home)), [(archived.resolve(), "codex")]
                )

    def test_timestamp_fallback_and_history_range_are_different(self):
        for value in (
            1609459200,
            1609459200000,
            "2021-01-01T00:00:00Z",
            "2020-12-31T19:00:00-05:00",
        ):
            self.assertEqual(scan.timestamp(value, -1), 1609459200)
            self.assertEqual(history.stamp(value), 1609459200)
        for value in (None, {}, "bad"):
            self.assertEqual(scan.timestamp(value, 42), 42)
            self.assertIsNone(history.stamp(value))
        for value, seconds in ((0, 0), (-10, -10), (1e20, 1e17)):
            self.assertEqual(scan.timestamp(value, 42), seconds)
            self.assertIsNone(history.stamp(value))
        with self.assertRaises(OverflowError):
            scan.timestamp(10**500, 42)
        self.assertIsNone(history.stamp(10**500))
