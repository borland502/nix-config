"""Exercise the home evaluation task without running Nix builds or activation."""

import os
from pathlib import Path
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]


class CheckHomesTest(unittest.TestCase):
    def run_task(self, system, failure="", serial=False):
        with tempfile.TemporaryDirectory() as tmp:
            bindir = Path(tmp) / "bin"
            bindir.mkdir()
            log = Path(tmp) / "calls"
            for name, script in {
                "uname": 'printf "%s\\n" "$FAKE_SYSTEM"',
                "nix": """printf '%s\\n' "$*" >> "$CALL_LOG"
case "$*" in *"$FAIL_PATTERN"*) [ -z "$FAIL_PATTERN" ] || exit 19;; esac
case "$*" in
  *mapAttrs*) printf '%s\\n' '{"first@host":"first.drv","arm@host":"arm.drv"}';;
  *attrNames*) printf '%s\\n' '["first@host","arm@host"]';;
esac""",
            }.items():
                exe = bindir / name
                exe.write_text("#!/bin/sh\n" + script + "\n")
                exe.chmod(0o755)
            env = dict(
                os.environ,
                PATH=str(bindir) + os.pathsep + os.environ["PATH"],
                CALL_LOG=str(log),
                FAKE_SYSTEM=system,
                FAIL_PATTERN=failure,
                HOMES_SERIAL="1" if serial else "0",
            )
            result = subprocess.run(
                ["task", "--taskfile", "taskfiles/quality.yml", "check:homes"],
                cwd=ROOT,
                env=env,
                capture_output=True,
                text=True,
            )
            return result, log.read_text().splitlines()

    def test_linux_evaluates_all_homes_without_build_or_activation(self):
        result, calls = self.run_task("Linux")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(len(calls), 1)
        self.assertIn("builtins.mapAttrs", calls[0])
        self.assertIn(".#homeConfigurations", calls[0])
        self.assertIn("activationPackage.drvPath", calls[0])
        self.assertTrue(calls[0].startswith("eval --json "))
        self.assertIn("first@host", result.stdout)
        self.assertIn("arm@host", result.stdout)

    def test_serial_mode_evaluates_homes_separately(self):
        result, calls = self.run_task("Linux", serial=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(len(calls), 3)
        self.assertIn("first@host", calls[1])
        self.assertIn("arm@host", calls[2])

    def test_darwin_also_evaluates_system(self):
        result, calls = self.run_task("Darwin")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(len(calls), 2)
        self.assertIn("#darwinConfigurations.darwin.system.drvPath", calls[1])
        self.assertTrue(calls[1].startswith("eval --raw "))

    def test_failed_home_evaluation_stops_task(self):
        result, calls = self.run_task("Darwin", "#homeConfigurations")
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(len(calls), 1)

    def test_failed_darwin_evaluation_fails_task(self):
        result, calls = self.run_task("Darwin", "#darwinConfigurations")
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(len(calls), 2)
