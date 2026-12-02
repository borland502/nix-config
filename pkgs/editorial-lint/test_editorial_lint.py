"""Integration checks against the installed checker and real Microsoft rules."""

import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

CHECKER = sys.argv.pop(1)


class EditorialLintTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.root = Path(self.directory.name)

    def run_check(self, *files):
        return subprocess.run(
            [CHECKER, *map(str, files)],
            cwd=self.root,
            text=True,
            capture_output=True,
            check=False,
        )

    def write(self, name, text):
        target = self.root / name
        target.write_text(text)
        return target

    def test_rules_apply_to_sources_without_changing_them(self):
        files = [
            self.write(
                "draft with spaces.md",
                "# Guide\n\nIn order to proceed, utilize the client.\n",
            ),
            self.write(
                "page.html", "<p>In order to proceed, utilize the client.</p>\n"
            ),
            self.write("alias.markdown", "In order to proceed, utilize the client.\n"),
            self.write(
                "alias.htm", "<p>In order to proceed, utilize the client.</p>\n"
            ),
            self.write("note.txt", "In order to proceed, utilize the client.\n"),
        ]
        originals = {p: p.read_bytes() for p in files}
        result = self.run_check(*files)
        self.assertIn(result.returncode, (0, 1), result.stderr)
        self.assertEqual(result.stderr, "")
        self.assertTrue(
            result.stdout.lstrip().startswith("{"), result.stdout + result.stderr
        )
        findings = json.loads(result.stdout)
        for file in files:
            alerts = findings[str(file)]
            self.assertTrue(any(a["Check"] == "Microsoft.Wordiness" for a in alerts))
            self.assertEqual(file.read_bytes(), originals[file])

    def test_code_is_excluded_and_project_config_cannot_disable_rules(self):
        self.write(".vale.ini", "[*.md]\nBasedOnStyles = Vale\n")
        source = self.write(
            "code.md",
            "# Guide\n\nUse the client.\n\n`utilize`\n\n```sh\nutilize --in-order-to\n```\n",
        )
        result = self.run_check(source)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stderr, "")
        self.assertFalse(any(json.loads(result.stdout).values()))
        source.write_text(
            source.read_text() + "\nIn order to proceed, utilize the client.\n"
        )
        result = self.run_check(source)
        alerts = json.loads(result.stdout)[str(source)]
        self.assertTrue(any(a["Check"] == "Microsoft.Wordiness" for a in alerts))

    def test_xhtml_lints_prose_skips_markup_and_preserves_source(self):
        text = """<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE html>
<html xmlns="http://www.w3.org/1999/xhtml" lang="en">
<head>
<title>Guide</title>
<style>/* utilize */</style>
<script>const example = "utilize";</script>
</head>
<body>
<p data-example="utilize">Use <code>utilize</code> &amp; read the guide.<br /></p>
<pre><code>utilize --in-order-to</code></pre>
<!-- utilize -->
</body>
</html>
"""
        source = self.write("page with spaces.xhtml", text)
        for prose in ("", "<p>In order to proceed, utilize the client.</p>"):
            with self.subTest(prose=prose):
                source.write_text(text.replace("</body>", prose + "\n</body>"))
                original = source.read_bytes()
                result = self.run_check(source)
                self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
                self.assertEqual(result.stderr, "")
                findings = json.loads(result.stdout)
                if prose:
                    self.assertTrue(
                        any(
                            a["Check"] == "Microsoft.Wordiness"
                            for a in findings[str(source)]
                        )
                    )
                else:
                    self.assertFalse(any(findings.values()))
                self.assertEqual(source.read_bytes(), original)

    def test_profiles_select_one_guide_for_each_supported_format(self):
        prose = "I use the client. It does not run. It doesn't run."
        for extension in ("md", "markdown", "html", "htm", "xhtml", "txt"):
            content = (
                f"<p>{prose}</p>"
                if extension in ("html", "htm", "xhtml")
                else prose
            )
            source = self.write(f"profile.{extension}", content)
            original = source.read_bytes()
            default = self.run_check(source)
            explicit = self.run_check("--profile", "microsoft", source)
            self.assertEqual(explicit.returncode, default.returncode)
            self.assertEqual(explicit.stdout, default.stdout)
            for profile, style, expected in (
                ("microsoft", "Microsoft", "Microsoft.Contractions"),
                ("google", "Google", "Google.FirstPerson"),
                ("redhat", "RedHat", "RedHat.Contractions"),
            ):
                with self.subTest(extension=extension, profile=profile):
                    result = self.run_check(f"--profile={profile}", source)
                    self.assertIn(result.returncode, (0, 1), result.stderr)
                    self.assertEqual(result.stderr, "")
                    checks = {
                        alert["Check"]
                        for alert in json.loads(result.stdout)[str(source)]
                    }
                    self.assertIn(expected, checks)
                    primary = {
                        check.split(".")[0]
                        for check in checks
                        if check.split(".")[0] in ("Microsoft", "Google", "RedHat")
                    }
                    self.assertEqual(primary, {style})
                    self.assertEqual(source.read_bytes(), original)

    def test_only_curated_supplements_run_in_each_profile(self):
        source = self.write(
            "time.md",
            "Meet at 12 PM and 3 PM in the afternoon. "
            "At the end of the day, it may work.\n",
        )
        for profile in ("microsoft", "google", "redhat"):
            with self.subTest(profile=profile):
                result = self.run_check("--profile", profile, source)
                self.assertIn(result.returncode, (0, 1), result.stderr)
                self.assertEqual(result.stderr, "")
                alerts = json.loads(result.stdout)[str(source)]
                for alert in alerts:
                    if alert["Check"] == "proselint.DateRedundancy":
                        self.assertNotIn("always night", alert["Message"])
                supplements = {
                    alert["Check"]: alert["Severity"]
                    for alert in alerts
                    if alert["Check"].startswith("proselint.")
                }
                self.assertEqual(
                    supplements,
                    {
                        "proselint.DateMidnight": "warning",
                        "proselint.DateRedundancy": "warning",
                    },
                )

    def test_redhat_repetition_is_reported_once(self):
        source = self.write("repeat.md", "The the client runs.\n")
        result = self.run_check("--profile", "redhat", source)
        self.assertIn(result.returncode, (0, 1), result.stderr)
        self.assertEqual(result.stderr, "")
        alerts = json.loads(result.stdout)[str(source)]
        repeats = [
            alert
            for alert in alerts
            if alert["Check"] in ("Vale.Repetition", "RedHat.RepeatedWords")
        ]
        self.assertEqual(len(repeats), 1, alerts)
        self.assertEqual(repeats[0]["Check"], "Vale.Repetition")

    def test_rejects_invalid_or_misplaced_profile_options(self):
        source = self.write("guide.md", "Use the client.\n")
        for args in (
            ("--profile",),
            ("--profile", "google"),
            ("--profile=", source),
            ("--profile", "../google", source),
            ("--profile", "unknown", source),
            ("--profile", "Google", source),
            ("--profile", "--help", source),
            ("--profile", "google", "--profile", "redhat", source),
            (source, "--profile", "google"),
            ("--config=other.ini", source),
        ):
            with self.subTest(args=args):
                result = self.run_check(*args)
                self.assertEqual(result.returncode, 2, result.stdout + result.stderr)
                self.assertTrue(result.stderr.strip())

    def test_error_findings_preserve_vale_exit_status(self):
        source = self.write("error.md", "It does not run.\n")
        result = self.run_check(source)
        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        self.assertEqual(result.stderr, "")
        self.assertTrue(
            any(
                a["Severity"] == "error" for a in json.loads(result.stdout)[str(source)]
            )
        )

    def test_rejects_unsupported_missing_and_implicit_inputs(self):
        pdf = self.write("export.pdf", "In order to proceed, utilize the client.")
        docx = self.write("export.docx", "In order to proceed, utilize the client.")
        for args in (
            (),
            (pdf,),
            (docx,),
            (self.root,),
            (self.root / "missing.md",),
            ("--config=other.ini",),
        ):
            with self.subTest(args=args):
                result = self.run_check(*args)
                self.assertEqual(result.returncode, 2, result.stdout + result.stderr)
                self.assertTrue(result.stderr.strip())

    def test_help_and_relative_filename_starting_with_dash(self):
        self.assertEqual(self.run_check("--help").returncode, 0)
        self.write("-draft.md", "Use the client.\n")
        result = self.run_check("./-draft.md")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stderr, "")
        self.assertFalse(any(json.loads(result.stdout).values()))


if __name__ == "__main__":
    unittest.main()
