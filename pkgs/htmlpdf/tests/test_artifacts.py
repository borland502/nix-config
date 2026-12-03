import ast
from pathlib import Path

from htmlpdf import artifacts, cli, reporting

SHARED = ("parse_pages", "preview_directory_lock", "save_pdf_atomically", "save_previews_atomically")


def test_output_helpers_live_in_artifacts_and_stay_importable_from_cli() -> None:
    for name in (*SHARED, "write_json"):
        assert getattr(artifacts, name).__module__ == "htmlpdf.artifacts"
    for name in SHARED:
        assert getattr(cli, name) is getattr(artifacts, name)
    assert reporting.write_json is artifacts.write_json


def test_reporting_no_longer_imports_the_cli_module() -> None:
    tree = ast.parse(Path(reporting.__file__).read_text(encoding="utf-8"))
    modules = {node.module for node in ast.walk(tree) if isinstance(node, ast.ImportFrom)}
    assert "htmlpdf.cli" not in modules


def test_parse_pages_keeps_requested_pages_inside_the_document() -> None:
    assert artifacts.parse_pages("1,3-4,9", 5) == [1, 3, 4]
    assert artifacts.parse_pages("all", 3) == [1, 2, 3]
    assert artifacts.parse_pages("none", 3) == []
