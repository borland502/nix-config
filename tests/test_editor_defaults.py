"""Check Linux editor coverage and the actual shared MIME glob database."""

import shutil
import subprocess
import tempfile
import tomllib
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DEFAULTS = ROOT / "chezmoi/dot_config/mimeapps/defaults.toml"
EXTRA_TYPES = ROOT / "home-manager/lib/editor-mime-types.xml"
EXTENSIONS = [
    "md",
    "markdown",
    "py",
    "js",
    "mjs",
    "cjs",
    "jsx",
    "ts",
    "tsx",
    "mts",
    "cts",
    "m2ts",
    "java",
    "go",
    "sh",
    "bash",
    "zsh",
    "ksh",
    "csh",
    "tcsh",
    "fish",
    "plist",
    "xml",
    "json",
    "jsonc",
    "json5",
    "jsonl",
    "jsonlines",
    "ndjson",
    "jsonld",
    "geojson",
    "topojson",
    "jsonseq",
    "json-seq",
]


class EditorDefaults(unittest.TestCase):
    def setUp(self):
        config = tomllib.loads(DEFAULTS.read_text())
        self.assertEqual(config["apps"]["editor"], "code.desktop")
        self.handlers = config["handlers"]

    def test_keep_other_defaults(self):
        for mime in (
            "text/plain",
            "application/octet-stream",
            "application/x-java",
            "video/mp4",
            "video/mp2t",
        ):
            self.assertNotEqual(self.handlers.get(mime), "editor")
        self.assertEqual(self.handlers["text/html"], "browser")
        self.assertEqual(self.handlers["inode/directory"], "filemanager")

    def test_editor_types(self):
        for mime in (
            "text/markdown",
            "text/x-python",
            "text/javascript",
            "text/x-java",
            "text/x-go",
            "application/xml",
            "application/json",
            "application/json5",
            "application/ld+json",
            "application/geo+json",
            "application/x-fishscript",
            "application/x-csh",
            "text/x-csh",
        ):
            self.assertEqual(self.handlers.get(mime), "editor", mime)
        types = ET.parse(EXTRA_TYPES).getroot()
        self.assertIn(
            "*.cjs", {g.attrib["pattern"] for g in types.iterfind(".//{*}glob")}
        )
        for item in types:
            mime = item.attrib["type"]
            self.assertEqual(self.handlers.get(mime), "editor", mime)
            for glob in item.findall("{*}glob"):
                self.assertIn(
                    glob.attrib["pattern"], {"*." + ext for ext in EXTENSIONS}
                )

    def test_shared_mime_info(self):
        updater = shutil.which("update-mime-database")
        if not updater:
            self.skipTest("shared-mime-info is unavailable")
        source = (
            Path(updater).resolve().parents[1]
            / "share/mime/packages/freedesktop.org.xml"
        )
        self.assertTrue(source.is_file(), source)
        with tempfile.TemporaryDirectory() as tmp:
            db = Path(tmp)
            packages = db / "packages"
            packages.mkdir()
            shutil.copy(source, packages)
            shutil.copy(EXTRA_TYPES, packages)
            subprocess.run([updater, str(db)], capture_output=True, check=True)
            globs = (db / "globs2").read_text().splitlines()

        for ext in EXTENSIONS:
            with self.subTest(ext=ext):
                matches = [
                    (int(weight), mime)
                    for line in globs
                    if not line.startswith("#")
                    for weight, mime, pattern, *_ in [line.split(":")]
                    if pattern == "*." + ext
                ]
                self.assertTrue(matches)
                highest = max(matches)[0]
                for weight, mime in matches:
                    if weight == highest:
                        self.assertEqual(self.handlers.get(mime), "editor", mime)
