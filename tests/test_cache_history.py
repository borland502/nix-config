"""Isolated retained-history checks for every capture adapter."""

import ast
import json
import os
import shutil
import sqlite3
import subprocess
import tempfile
import unittest
from contextlib import closing
from pathlib import Path

BIN = Path(__file__).resolve().parents[1] / "chezmoi/dot_local/bin"
SCANNER = BIN / "executable_cache-scan"
STAMP = "2021-02-17T10:00:00Z"


class CacheHistoryTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name)
        self.cache = self.home / "shared"
        self.cache.mkdir()
        self.env = {
            "HOME": str(self.home),
            "PATH": os.environ["PATH"],
            "TZ": "UTC",
            "CACHE_DIR": str(self.cache),
            "XDG_CACHE_HOME": str(self.home / "xdg"),
            "XDG_CONFIG_HOME": str(self.home / "config"),
            "CODEX_HOME": str(self.home / "custom"),
            "PYTHONDONTWRITEBYTECODE": "1",
        }
        self.db = self.home / "xdg/agent-scan-index/history.sqlite3"

    def scan(self, *args):
        result = subprocess.run(
            [str(SCANNER), *args],
            env=self.env,
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        return result.stdout

    def refresh(self):
        return self.scan("--history", "refresh")

    def hits(self, *args):
        output = self.scan("--history", "search", *args, "--json")
        return [json.loads(line) for line in output.splitlines()]

    def write(self, file, *events):
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_text(
            "".join(json.dumps({"timestamp": STAMP, **e}) + "\n" for e in events)
        )

    def test_all_captured_agents_keep_searchable_requests_and_answers(self):
        fixtures = {
            "claude": (
                "projects-source/project/s.jsonl",
                [
                    {
                        "type": "user",
                        "uuid": "u",
                        "message": {"content": "unique-private-request"},
                    },
                    {
                        "type": "assistant",
                        "uuid": "a",
                        "parentUuid": "u",
                        "message": {
                            "stop_reason": "end_turn",
                            "content": [{"type": "text", "text": "private-response"}],
                        },
                    },
                ],
            ),
            "copilot": (
                "session-state-source/s/events.jsonl",
                [
                    {
                        "type": "user.message",
                        "id": "q",
                        "data": {
                            "content": "unique-private-request",
                            "interactionId": "t",
                        },
                    },
                    {
                        "type": "assistant.message",
                        "id": "a",
                        "data": {
                            "content": "private-response",
                            "phase": "final_answer",
                            "interactionId": "t",
                        },
                    },
                ],
            ),
            "codex": (
                "archived_sessions-source/s.jsonl",
                [
                    {"type": "session_meta", "payload": {"id": "s"}},
                    {
                        "type": "response_item",
                        "payload": {
                            "type": "message",
                            "role": "user",
                            "content": [
                                {"type": "input_text", "text": "unique-private-request"}
                            ],
                        },
                    },
                    {
                        "type": "response_item",
                        "payload": {
                            "type": "message",
                            "role": "assistant",
                            "phase": "final_answer",
                            "content": "private-response",
                        },
                    },
                ],
            ),
        }
        tree = ast.parse((BIN / "executable_agent-cache-capture").read_text())
        agents = next(
            ast.literal_eval(n.value)
            for n in tree.body
            if isinstance(n, ast.Assign)
            and any(isinstance(t, ast.Name) and t.id == "AGENTS" for t in n.targets)
        )
        self.assertEqual(set(agents), set(fixtures))
        capture = self.home / "retained"
        self.env["AGENT_CACHE_CAPTURE_ROOT"] = str(capture)
        for agent, (rel, events) in fixtures.items():
            self.write(capture / "capture" / agent / rel, *events)
        self.refresh()
        for agent in agents:
            with self.subTest(agent=agent):
                query = ("--agent", agent, "--on", "2021-02-17", "--preview")
                self.assertEqual(
                    [
                        h["preview"]
                        for h in self.hits("unique", "--kind", "request", *query)
                    ],
                    ["unique-private-request"],
                )
                self.assertEqual(
                    [
                        h["preview"]
                        for h in self.hits("response", "--kind", "answer", *query)
                    ],
                    ["private-response"],
                )
        self.assertEqual(self.db.stat().st_mode & 0o777, 0o600)
        self.assertNotIn(b"unique-private-request", self.db.read_bytes())
        self.assertNotIn(b"private-response", self.db.read_bytes())

    @staticmethod
    def codex_message(text, turn=None, *, answer=False, completed=False):
        if completed:
            return {
                "type": "event_msg",
                "payload": {
                    "type": "item_completed",
                    "turn_id": turn,
                    "item": {
                        "type": "AgentMessage" if answer else "UserMessage",
                        "phase": "final_answer",
                        "content": text,
                    },
                },
            }
        return {
            "type": "response_item",
            "payload": {
                "type": "message",
                "role": "assistant" if answer else "user",
                "phase": "final_answer",
                "turn_id": turn,
                "content": text,
            },
        }

    def test_codex_response_only_markup_and_injected_context(self):
        prompts = ["<draft>Review this</draft>", "<p>Translate this</p>", "2 < 3"]
        injected = [
            "# AGENTS.md instructions",
            "  <environment_context>context</environment_context>",
            "<user_instructions>rules</user_instructions>",
            "<turn_aborted>interrupted</turn_aborted>",
            "<user_shell_command>output</user_shell_command>",
            "<subagent_notification>result</subagent_notification>",
            "<recommended_plugins>suggestions</recommended_plugins>",
            "<codex_internal_context>details</codex_internal_context>",
            '<codex_internal_context type="state">context</codex_internal_context>',
        ]
        self.write(
            self.home / "custom/sessions/legacy.jsonl",
            *(self.codex_message(text) for text in prompts + injected),
        )
        self.refresh()
        self.assertCountEqual(
            [r["preview"] for r in self.hits("--kind", "request", "--preview")],
            prompts,
        )

    def test_codex_mixed_formats_match_once_and_keep_unpaired_turns(self):
        message = self.codex_message
        self.write(
            self.home / "custom/sessions/mixed.jsonl",
            message("old question", "old"),
            message("old answer", "old", answer=True),
            message("repeat"),
            message("repeat", "other"),
            message("repeat", "new"),
            message("repeat", "new", completed=True),
            message("new answer", "new", answer=True, completed=True),
            message("new answer", answer=True),
            message("again"),
            message("again"),
            message("again", "last", completed=True),
        )
        self.refresh()
        questions = self.hits("--kind", "request", "--with-answer", "--preview")
        self.assertCountEqual([r["line"] for r in questions], [1, 3, 4, 6, 10, 11])
        answers = {
            r["turn"]: r["answer"]["preview"] for r in questions if r.get("answer")
        }
        self.assertEqual(answers, {"old": "old answer", "new": "new answer"})
        self.assertCountEqual(
            [r["line"] for r in self.hits("--kind", "answer")], [2, 7]
        )

    def test_codex_image_markers_do_not_duplicate_completed_messages(self):
        message = self.codex_message
        marker = "<image name=[Image #1]> </image>"
        self.write(
            self.home / "custom/sessions/images.jsonl",
            message(marker + " describe this"),
            message("describe this", "pic", completed=True),
            message(marker + " other picture"),
            message("<image>user markup</image>"),
            message(marker),
        )
        self.refresh()
        self.assertCountEqual(
            [r["line"] for r in self.hits("--kind", "request")], [2, 3, 4, 5]
        )
        hits = self.hits("image", "--session", "images", "--preview")
        self.assertIn(marker, [r["preview"] for r in hits])

    def test_codex_refresh_reparses_unchanged_legacy_sources_once(self):
        self.write(
            self.home / "custom/sessions/legacy.jsonl",
            self.codex_message("existing question"),
        )
        self.refresh()
        with closing(sqlite3.connect(self.db)) as db, db:
            db.execute(
                "UPDATE sources SET signature = 'messages-v4:' || substr(signature, "
                "instr(signature, ':') + 1) WHERE source_type = 'codex'"
            )
        self.assertIn("parsed=1", self.refresh())
        self.assertIn("parsed=0", self.refresh())

    def test_native_mirror_deletion_keeps_repeated_messages_and_turns(self):
        src = self.home / "custom/sessions/s.jsonl"
        mirror = self.cache / "agent-capture/capture/codex/sessions-copy/s.jsonl"

        def item(index, kind, text):
            return {
                "type": "event_msg",
                "payload": {
                    "type": "item_completed",
                    "thread_id": "s",
                    "turn_id": "t",
                    "item": {
                        "id": index,
                        "type": kind,
                        "phase": "final_answer",
                        "content": text,
                    },
                },
            }

        events = [
            {"type": "session_meta", "payload": {"id": "s"}},
            item(1, "UserMessage", "a-question"),
            item(2, "UserMessage", "a-question"),
            item(3, "AgentMessage", "answer"),
        ]
        for f in (src, mirror):
            self.write(f, *events)
        self.refresh()
        self.assertIn("parsed=0", self.refresh())
        for f in (src, mirror):
            hits = self.hits("question", "--oldest", "--with-answer", "--preview")
            self.assertEqual([h["line"] for h in hits], [2, 3])
            self.assertEqual(hits[0]["answer"]["preview"], "answer")
            f.unlink()
            self.refresh()
        self.assertEqual(self.hits("question"), [])

    def test_search_includes_private_snapshots_across_keys_without_rewriting(self):
        history = self.home / "config/claude/history.jsonl"
        entry = {"display": "joined original", "sessionId": "a"}
        self.write(history, entry)
        self.refresh()
        remote = self.home / "remote"
        self.db.parent.rename(remote)
        restored = self.home / "same-key"
        self.write(
            history,
            entry,
            {
                "display": "joined latest",
                "sessionId": "b",
                "timestamp": "2026-02-01T00:00:00Z",
            },
        )
        self.refresh()
        shutil.copytree(self.db.parent, restored)
        self.write(history, entry)
        self.refresh()
        sources = [remote, restored, self.db.parent]

        def snapshot_state():
            return {
                f: (f.stat().st_mtime_ns, f.read_bytes())
                for root in sources
                for f in root.iterdir()
            }

        before = snapshot_state()
        opts = [
            "--include-snapshot",
            str(remote),
            "--include-snapshot",
            str(restored),
            "--include-snapshot",
            str(remote),
        ]
        results = self.hits("joined", *opts, "--agent", "claude", "--preview")
        self.assertEqual(len(results), 3)
        self.assertEqual(results[0]["session"], "b")
        self.assertEqual(results[0]["indexes"], [str(restored)])
        self.assertEqual(
            [row["preview"] for row in results if "local" in row["indexes"]],
            ["joined original"],
        )
        self.assertTrue(
            all(
                "joined" not in row["preview"]
                for row in results
                if "local" not in row["indexes"]
            )
        )
        self.assertIn(["local", str(restored)], [r["indexes"] for r in results])
        self.assertEqual(self.hits("joined", *opts, "--limit", "1")[0]["session"], "b")
        self.assertEqual(
            self.hits("joined", *opts, "--oldest", "--limit", "1")[0]["session"], "a"
        )
        self.assertEqual(
            self.scan("--history", "search", "joined", *opts, "--count").strip(), "3"
        )
        self.assertEqual(
            self.scan(
                "--history", "search", "joined", *opts, "--year", "2021", "--count"
            ).strip(),
            "2",
        )
        self.assertIn(str(remote), self.scan("--history", "search", "joined", *opts))
        self.assertEqual(len(self.hits("joined")), 1)
        self.assertEqual(before, snapshot_state())

    def test_mismatched_snapshot_rejects_partial_search_results(self):
        self.write(
            self.home / "config/claude/history.jsonl",
            {"sessionId": "a", "display": "test"},
        )
        self.refresh()
        bad = self.home / "bad"
        shutil.copytree(self.db.parent, bad)
        (bad / "history.key").write_bytes(bytes(32))
        result = subprocess.run(
            [SCANNER, "--history", "search", "test", "--include-snapshot", bad],
            check=False,
            env=self.env,
            capture_output=True,
            text=True,
        )
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("mismatch", result.stderr.lower())
        self.assertFalse(result.stdout)

    def test_automation_is_excluded_and_history_append_is_safe(self):
        src = self.home / ".copilot/session-state/s/events.jsonl"
        self.write(
            src,
            *[
                {"type": "user.message", "data": {"content": "automation", **d}}
                for d in (
                    {"source": "skill-example"},
                    {"parentAgentTaskId": "p"},
                    {"source": "instruction-discovery"},
                )
            ],
        )
        self.write(
            self.home / "custom/sessions/child.jsonl",
            {
                "type": "session_meta",
                "payload": {"id": "child", "source": {"subagent": {}}},
            },
            {
                "type": "response_item",
                "payload": {"type": "message", "role": "user", "content": "automation"},
            },
        )
        history = self.home / "config/claude/history.jsonl"
        entry = {"display": "original input", "sessionId": "c"}
        self.write(history, entry, {"display": "/clear", "sessionId": "c"})
        self.refresh()
        self.assertFalse(self.hits("automation"))
        self.assertEqual(len(self.hits("--kind", "command")), 1)
        with history.open("a") as stream:
            stream.write(
                json.dumps({"timestamp": STAMP, "sessionId": "c", "display": "later"})
                + "\n"
            )
        self.assertEqual(
            self.hits("original", "--preview")[0]["preview"], "original input"
        )
        self.write(history, {"display": "replacement", "sessionId": "c"})
        self.assertEqual(
            self.hits("original", "--preview")[0]["preview"],
            "[source changed or unavailable]",
        )
        self.refresh()
        self.assertFalse(self.hits("original"))

    def test_claude_native_turn_survives_metadata_and_typed_history(self):
        self.write(
            self.home / "config/claude/history.jsonl",
            {"sessionId": "c", "display": "my original request"},
        )
        self.write(
            self.home / "config/claude/projects/proj/c.jsonl",
            {
                "type": "user",
                "uuid": "start",
                "message": {"content": "my original request"},
            },
            {"type": "progress", "uuid": "progress", "parentUuid": "start"},
            {
                "type": "assistant",
                "uuid": "end",
                "parentUuid": "progress",
                "message": {"stop_reason": "end_turn", "content": "done"},
            },
        )
        self.refresh()
        self.assertEqual(len(self.hits("--kind", "request")), 1)
        (hit,) = self.hits("--kind", "message", "--with-answer", "--preview")
        self.assertEqual(hit["answer"]["preview"], "done")
        self.assertEqual(hit["turn"], hit["answer"]["turn"])

    def test_copilot_pairing_requires_same_interaction(self):
        self.write(
            self.home / "config/copilot/session-state/example/events.jsonl",
            {"type": "user.message", "data": {"content": "test", "interactionId": "a"}},
            {
                "type": "assistant.message",
                "data": {"content": "unrelated", "interactionId": "b"},
            },
            {
                "type": "assistant.message",
                "data": {
                    "content": "working",
                    "interactionId": "a",
                    "phase": "commentary",
                },
            },
            {
                "type": "assistant.message",
                "data": {
                    "content": "complete",
                    "interactionId": "a",
                    "phase": "final_answer",
                },
            },
        )
        self.refresh()
        (hit,) = self.hits("--with-answer", "--preview")
        self.assertEqual(hit["answer"]["preview"], "complete")

    def test_nightly_job_refreshes_archived_paths_without_exposing_text(self):
        log = self.cache / "session_call_old.skills.log.zst"
        log.write_bytes(b"not decoded for path indexing")
        os.utime(log, (1609556700, 1609556700))
        self.scan("--audit", "--limit", "0")
        self.assertEqual(len(self.hits("--session", "call_old", "--year", "2021")), 1)
        self.assertFalse(self.hits("--session", "call_old", "--year", "2022"))
        with closing(sqlite3.connect(self.db)) as db:
            self.assertEqual(list(db.execute("pragma foreign_key_check")), [])

    def test_only_successful_edit_paths_are_searchable(self):
        claude = self.home / "config/claude/projects/a/s.jsonl"
        self.write(
            claude,
            {
                "type": "assistant",
                "message": {
                    "content": [
                        {
                            "type": "tool_use",
                            "name": "Edit",
                            "id": "c",
                            "input": {"file_path": "verified-claude.py"},
                        }
                    ]
                },
            },
            {
                "type": "user",
                "message": {
                    "content": [
                        {"type": "tool_result", "tool_use_id": "c", "is_error": False}
                    ]
                },
            },
        )
        copilot = self.home / "config/copilot/session-state/s/events.jsonl"
        self.write(
            copilot,
            {
                "type": "tool.execution_start",
                "data": {
                    "toolCallId": "x",
                    "toolName": "apply_patch",
                    "arguments": "*** Begin Patch\n*** Update File: verified-copilot.py\n*** End Patch",
                },
            },
            {
                "type": "tool.execution_complete",
                "data": {"toolCallId": "x", "success": True},
            },
            {
                "type": "tool.execution_start",
                "data": {
                    "toolCallId": "y",
                    "toolName": "edit",
                    "arguments": {"path": "rejected.py"},
                },
            },
            {
                "type": "tool.execution_complete",
                "data": {"toolCallId": "y", "success": False},
            },
        )
        codex = self.home / "custom/sessions/s.jsonl"
        self.write(
            codex,
            {
                "type": "event_msg",
                "payload": {
                    "type": "item_completed",
                    "item": {
                        "type": "FileChange",
                        "id": "z",
                        "status": "completed",
                        "changes": [{"path": "verified-codex.py"}],
                    },
                },
            },
        )
        self.refresh()
        self.assertEqual(
            {r["agent"] for r in self.hits("verified", "--kind", "edit")},
            {"claude", "copilot", "codex"},
        )
        self.assertFalse(self.hits("rejected"))
