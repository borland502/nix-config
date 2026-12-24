"""Exercise the installed command offline against the pinned example set."""

import json
import os
import subprocess
import sys
from pathlib import Path
from xml.etree import ElementTree


def run(*args, fails=False):
    result = subprocess.run(
        [sys.argv[1], *args], capture_output=True, text=True, check=False
    )
    if (result.returncode != 0) != fails:
        raise AssertionError((args, result.returncode, result.stdout, result.stderr))
    return result.stdout


def main():
    fixtures = Path(sys.argv[2])
    samples = {
        "mermaid": "sample-flowchart.mmd",
        "drawio": "sample-architecture.drawio",
        "plantuml": "sample-sequence.puml",
        "excalidraw": "sample-whiteboard.excalidraw",
    }
    for kind, name in samples.items():
        data = json.loads(run("import", kind, fixtures / name, "--json"))
        assert data, kind
    assert "Orders Service" in run("import", "mermaid", fixtures / samples["mermaid"])
    run("import", "unknown", "missing", fails=True)
    assert "architecture" in run("list").splitlines()
    assert "diagram-design" in run("doctor")
    assert (Path(run("path").strip()) / "references" / "type-architecture.md").is_file()
    html = Path("test diagram.html")
    run("start", "architecture", html, "--theme", "monokai")
    original = html.read_text()
    assert "fonts.googleapis.com" not in original
    colors = dict(line.rstrip(";").split(": ") for line in run("profile").splitlines())
    assert all(value in original for value in colors.values())
    assert "rgba(240,138,89," not in original
    run("start", "data-flow", "data.html", "--theme", "monokai")
    assert colors["--color-paper"] in Path("data.html").read_text()
    # Upstream ships both minified and multiline stylesheet tags.
    for name in ("org-chart", "loop-terminal"):
        result = Path(f"{name}.html")
        run("start", name, result)
        assert "fonts.googleapis.com" not in result.read_text()
    run("start", "architecture", html, fails=True)
    assert html.read_text() == original
    run("start", "../references/export", "bad.html", fails=True)
    run("check", html)
    svg = Path("export.svg")
    run("export", html, svg)
    assert "fonts.googleapis.com" not in svg.read_text()
    assert colors["--color-paper"] in svg.read_text()
    assert colors["--color-accent"] in svg.read_text()
    assert 'fill="#2d3142"' not in svg.read_text()
    xml = ElementTree.parse(svg).getroot()
    assert xml.tag.endswith("}svg") and xml.get("viewBox")
    assert xml.find("{*}title") is not None
    run("export", html, svg, fails=True)
    run("export", html, "test.jpg", fails=True)
    os.environ["DIAGRAM_BROWSER"] = "/missing/browser"
    assert "missing" in run("doctor")
    run("export", html, "unavailable.png", fails=True)
    assert not Path("unavailable.png").exists()
    library = Path(run("path").strip())
    assert not (library / "scripts/export_pdf.py").exists()
    os.environ["PATH"] = str(Path.cwd())
    assert "missing htmlpdf" in run("doctor")
    run("export", html, "unavailable.pdf", fails=True)
    assert not Path("unavailable.pdf").exists()
    converter = Path("htmlpdf")
    converter.write_text(
        f"#!{sys.executable}\n"
        "import sys\n"
        "from pathlib import Path\n"
        "assert sys.argv[1] == 'convert' and '--strict' in sys.argv\n"
        "assert sys.argv[sys.argv.index('--paper')+1] == 'a4'\n"
        "Path(sys.argv[sys.argv.index('-o')+1]).write_text('local converter')\n"
    )
    converter.chmod(0o700)
    run("export", html, "local.pdf", "--page-size", "a4")
    assert Path("local.pdf").read_text() == "local converter"
    converter.write_text(f"#!{sys.executable}\nraise SystemExit(2)\n")
    run("export", html, "failed.pdf", fails=True)
    assert not Path("failed.pdf").exists()
    html.write_text(original.replace("</body>", "<script>alert(1)</script></body>"))
    run("check", html, fails=True)
    run("export", html, "rejected.svg", fails=True)
    assert not Path("rejected.svg").exists()
    print("diagram-design checks passed")


if __name__ == "__main__":
    main()
