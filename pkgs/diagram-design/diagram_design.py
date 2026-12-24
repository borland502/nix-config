"""Run the pinned diagram helpers with local fonts and disposable browser state."""

import argparse
import os
import re
import shutil
import subprocess
import sys
import tempfile
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SCRIPTS = ROOT / "scripts"
ASSETS = ROOT / "assets"


def helper(name, *args):
    subprocess.run([sys.executable, "-P", SCRIPTS / f"{name}.py", *args], check=True)


def browser():
    if override := os.environ.get("DIAGRAM_BROWSER"):
        return shutil.which(override)
    for name in (
        "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
        "/Applications/Chromium.app/Contents/MacOS/Chromium",
        "google-chrome",
        "google-chrome-stable",
        "chromium",
        "chromium-browser",
    ):
        if found := shutil.which(name):
            return found
    return None


def profile():
    with (ROOT / "monokai.toml").open("rb") as stream:
        palette = tomllib.load(stream)["palette"]
    return {
        "paper": palette["base00"],
        "ink": palette["base06"],
        "muted": palette["base05"],
        "accent": palette["base0C"],
        "panel": palette["base01"],
        "soft": palette["base04"],
        "link": palette["base0B"],
    }


def recolor(text):
    # The pinned examples mix CSS variables, literal SVG paint and alpha tints.
    colors = profile()
    mapping = {
        "#2d3142": colors["paper"],
        "#f5f5f5": colors["ink"],
        "#bfc0c0": colors["muted"],
        "#f08a59": colors["accent"],
        "#393e53": colors["panel"],
        "#949eb2": colors["soft"],
        "#739fdf": colors["link"],
    }

    def paint(match):
        if match[1]:
            return mapping.get(match[1].lower(), match[0])
        rgb = tuple(map(int, match.group(2, 3, 4)))
        if any(value > 255 for value in rgb):
            return match[0]
        value = mapping.get("#" + bytes(rgb).hex())
        if not value:
            return match[0]
        return "rgba(" + ",".join(map(str, bytes.fromhex(value[1:]))) + ","

    return re.sub(
        r"(#[\da-f]{6})\b|rgba\(\s*(\d+),\s*(\d+),\s*(\d+),",
        paint,
        text,
        flags=re.IGNORECASE,
    )


def examples(theme):
    suffix = "-dark" if theme == "monokai" else ""
    return {
        file.stem.removeprefix("example-").removesuffix(suffix): file
        for file in ASSETS.glob(f"example-*{suffix}.html")
        if suffix or not file.stem.endswith(("-dark", "-full", "-animated"))
    }


def check(source):
    helper("self_check", "--offline", source.resolve())
    helper("verify_geometry", source.resolve())


def start(args, output):
    source = examples(args.theme).get(args.kind)
    if not source:
        raise ValueError(f"Unknown example. Run list --theme {args.theme}")
    if output.suffix != ".html":
        raise ValueError("Use a .html output for the editable diagram")
    text = re.sub(
        r"<link\b[^>]*\bfonts\.googleapis\.com[^>]*>",
        "",
        source.read_text(encoding="utf-8"),
    )
    if args.theme == "monokai":
        text = recolor(text)
        # htmlpdf prints a white sheet. Keep the dark background behind headings.
        style = (
            "<style>@media print { .frame { background: "
            + profile()["paper"]
            + "; padding: 1rem; } }</style>"
        )
        text = text.replace("</head>", style + "</head>", 1)
    output.write_text(text, encoding="utf-8")
    check(output)


def export(args, output):
    source = args.source.resolve()
    fmt = output.suffix
    if fmt not in (".svg", ".png", ".pdf"):
        raise ValueError("Choose a .svg, .png or .pdf destination")
    if args.scale is not None and fmt != ".png":
        raise ValueError("--scale applies to PNG only")
    if args.page_size and fmt != ".pdf":
        raise ValueError("--page-size applies to PDF only")
    # Validate the exact bytes that will be rendered, away from sibling files.
    snapshot = output.with_name("source.html")
    shutil.copyfile(source, snapshot)
    check(snapshot)
    if fmt == ".svg":
        helper("export_svg", snapshot, output, "--system-fonts")
        return
    if fmt == ".pdf":
        converter = shutil.which("htmlpdf")
        if not converter:
            raise ValueError("PDF export requires the local htmlpdf command on PATH")
        subprocess.run(
            [
                converter,
                "convert",
                snapshot,
                "-o",
                output,
                "--paper",
                args.page_size or "tabloid",
                "--landscape",
                "--layout-width",
                "1200",
                "--no-footer",
                "--keep-theme",
                "--keep-diagram-direction",
                "--strict",
            ],
            check=True,
        )
        return
    executable = browser()
    if not executable:
        raise ValueError("Set DIAGRAM_BROWSER to a local Chromium or Chrome executable")
    os.environ["DIAGRAM_BROWSER"] = executable
    helper("export_png", snapshot, output, args.scale or "2")


def main():
    parser = argparse.ArgumentParser(prog="diagram-design", description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("doctor", help="report local dependencies")
    commands.add_parser("profile", help="show the shared Monokai CSS colors")
    commands.add_parser("path", help="locate the examples and reference library")
    listing = commands.add_parser("list", help="list available example names")
    starter = commands.add_parser("start", help="copy an editable example")
    starter.add_argument("kind")
    starter.add_argument("output", type=Path)
    for sub in (starter, listing):
        sub.add_argument("--theme", choices=("light", "monokai"), default="light")
    extract = commands.add_parser(
        "import", help="extract a digest or JSON for redrawing"
    )
    extract.add_argument(
        "kind", choices=("mermaid", "plantuml", "excalidraw", "drawio")
    )
    extract.add_argument("source", type=Path)
    extract.add_argument("--json", action="store_true")
    extract.add_argument("--select", help="diagram or page index, page name, or all")
    extract.add_argument("--max-rows", type=int, default=40)
    commands.add_parser(
        "check", help="check HTML, accessibility and geometry"
    ).add_argument("source", type=Path)
    render = commands.add_parser(
        "export", help="validate and export a trusted local diagram"
    )
    render.add_argument("source", type=Path)
    render.add_argument("output", type=Path)
    render.add_argument("--scale", choices=("1", "2", "3", "4"))
    render.add_argument("--page-size", choices=("a4", "legal", "letter", "tabloid"))
    args = parser.parse_args()
    if args.command == "path":
        print(ROOT)
    elif args.command == "doctor":
        print("diagram-design", (ROOT / "revision").read_text().strip())
        print("Library:", ROOT)
        print("PNG browser:", browser() or "missing (set DIAGRAM_BROWSER)")
        print("PDF converter:", shutil.which("htmlpdf") or "missing htmlpdf")
    elif args.command == "profile":
        for role, color in profile().items():
            print(f"--color-{role}: {color};")
    elif args.command == "list":
        print(*sorted(examples(args.theme)), sep="\n")
    elif args.command == "import":
        options = ["--json"] if args.json else []
        if args.select:
            if args.kind == "excalidraw":
                parser.error("Excalidraw scenes have no page selector")
            options.extend(
                ["--page" if args.kind == "drawio" else "--diagram", args.select]
            )
        helper(
            f"{args.kind}_extract",
            args.source.resolve(),
            "--max-rows",
            str(args.max_rows),
            *options,
        )
    elif args.command == "check":
        check(args.source)
    else:
        with tempfile.TemporaryDirectory() as folder:
            output = Path(folder) / ("result" + args.output.suffix)
            (start if args.command == "start" else export)(args, output)
            with output.open("rb") as src, args.output.open("xb") as dest:
                shutil.copyfileobj(src, dest)
        print(args.output)


if __name__ == "__main__":
    try:
        main()
    except subprocess.CalledProcessError as exc:
        sys.exit(exc.returncode)
    except (OSError, ValueError) as exc:
        sys.exit(f"diagram-design: {exc}")
