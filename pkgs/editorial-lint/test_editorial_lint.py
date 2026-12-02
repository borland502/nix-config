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
