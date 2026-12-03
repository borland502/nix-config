"""`htmlpdf form`: inspect, edit, compare and fill fillable PDFs that already exist."""

from __future__ import annotations

import argparse
import json
import os
import sys
import unicodedata
import shutil
import tempfile
from contextlib import ExitStack, contextmanager
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pymupdf

from htmlpdf.artifacts import parse_pages, preview_directory_lock, save_previews_atomically, validate_form_preview, write_json
from htmlpdf.forms import (
    SCHEMA_VERSION,
    FieldSpec,
    FormError,
    compare_forms,
    capture_flattened_widgets,
    edit_text,
    field_contract,
    fill_form,
    form_settings,
    verify_fill,
)


def _resolve(path: str) -> Path:
    return Path(path).expanduser().resolve()


def _open(path: Path) -> pymupdf.Document:
    if not path.is_file():
        raise FormError(f"no such PDF {path}")
    doc = pymupdf.open(path)
    if doc.needs_pass:
        doc.close()
        raise FormError(f"{path} is password protected")
    return doc


def _output(source: Path, output: str | None) -> Path:
    if not output:
        raise FormError("-o/--output is required")
    target = _resolve(output)
    if _path_contains(target, source) and _path_contains(source, target):
        raise FormError("output must differ from the input; keep the original for comparison")
    return target


def _path_contains(parent: Path, child: Path) -> bool:
    """Compare components using the filesystem rules of their existing parent."""
    if len(parent.parts) > len(child.parts):
        return False
    current = Path(parent.anchor)
    for left, right in zip(parent.parts[1:], child.parts[1:]):
        probe = current
        while not probe.exists() and probe != probe.parent:
            probe = probe.parent
        insensitive = False
        if sys.platform == "darwin":
            try:
                insensitive = os.pathconf(probe, 11) == 0  # _PC_CASE_SENSITIVE
            except OSError:
                pass
            left, right = unicodedata.normalize("NFD", left), unicodedata.normalize("NFD", right)
        if insensitive:
            left, right = left.casefold(), right.casefold()
        if left != right:
            return False
        current /= left
    return True


def _different(target: Path, *protected: Path) -> None:
    for path in protected:
        if (_path_contains(target, path) and _path_contains(path, target)) or (target.exists() and path.exists() and target.samefile(path)):
            raise FormError("output and report paths must differ from all input paths and each other")


def _report_path(value: str | None, *protected: Path) -> Path | None:
    if not value:
        return None
    result = _resolve(value)
    _different(result, *protected)
    for path in protected:
        if _path_contains(path, result) or _path_contains(result, path):
            raise FormError("report and protected paths must not contain one another")
        preview = path.with_name(f"{path.stem}-preview")
        lock = preview.with_name(f".{preview.name}.lock")
        if _path_contains(lock, result) or _path_contains(preview, result):
            raise FormError("report path must be outside preview directories")
    return result


@contextmanager
def _restore_report_on_failure(report: Path) -> Iterator[None]:
    if report.exists() and not report.is_file():
        raise FormError(f"report destination must be a file: {report}")
    report.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=report.parent) as scratch:
        backup = Path(scratch) / "previous"
        if report.exists():
            shutil.copy2(report, backup)
        try:
            yield
        except BaseException:
            if backup.exists():
                os.replace(backup, report)
            else:
                report.unlink(missing_ok=True)
            raise


@contextmanager
def _restore_preview_on_failure(preview: Path) -> Iterator[None]:
    """Keep the prior generation until the PDF has been published under the same lock."""
    previous = preview.resolve() if preview.is_symlink() else None
    with tempfile.TemporaryDirectory(dir=preview.parent) as scratch:
        backup = Path(scratch) / "previous"
        if previous is not None:
            backup.symlink_to(os.readlink(preview))
        try:
            yield
        except BaseException:
            current = preview.resolve() if preview.is_symlink() else None
            if current is not None and current != previous:
                if previous is None:
                    preview.unlink()
                else:
                    os.replace(backup, preview)
                shutil.rmtree(current, ignore_errors=True)
            raise
        if previous is not None and previous != preview.resolve() and (previous / ".htmlpdf-preview.json").is_file():
            shutil.rmtree(previous, ignore_errors=True)


@contextmanager
def _candidate(
    doc: pymupdf.Document, output: Path, *, preview: bool, protected: tuple[Path, ...], report: Path | None = None
) -> Iterator[Path]:
    preview_dir = output.with_name(f"{output.stem}-preview")
    output.parent.mkdir(parents=True, exist_ok=True)
    with preview_directory_lock(preview_dir), ExitStack() as rollback:
        if preview:
            validate_form_preview(output, protected)
            rollback.enter_context(_restore_preview_on_failure(preview_dir))
        if report is not None:
            rollback.enter_context(_restore_report_on_failure(report))
        descriptor, name = tempfile.mkstemp(prefix=f".{output.stem}.htmlpdf-", suffix=output.suffix, dir=output.parent)
        candidate = Path(name)
        try:
            os.close(descriptor)
            candidate.unlink()
            doc.save(candidate, garbage=3, deflate=True)
            yield candidate
            os.replace(candidate, output)
        finally:
            candidate.unlink(missing_ok=True)


def _previews(pdf: Path, spec: str, dpi: int, default_pages: list[int], *, candidate: Path | None = None) -> None:
    with pymupdf.open(candidate or pdf) as doc:
        pages = default_pages if spec == "auto" else parse_pages(spec, doc.page_count)
        if pages:
            out_dir = save_previews_atomically(doc, pdf, pages, dpi, lock_held=candidate is not None,
                                               source_path=candidate, preserve_unmarked=True)
            print(f"  previews: {out_dir}/page-NN.png for pages {pages}")


def _print_contract(specs: list[FieldSpec]) -> None:
    print(f"  fields ({len(specs)}):" if specs else "  no form fields")
    for spec in specs:
        value = f" value={spec.value!r}" if spec.value and spec.value != "Off" else ""
        print(f"    p{spec.page} {spec.type:<11} {spec.name!r} rect={list(spec.rect)} flags={spec.flags} {spec.structure}{value}")


def _print_compare(report: dict[str, Any]) -> None:
    summary = report["summary"]
    print(f"  field contract: {summary['fields']} fields, {summary['errors']} errors, {summary['warnings']} warnings")
    for issue in report["issues"]:
        where = f"p{issue['page']}" if issue.get("page") else "document"
        print(f"  {issue['severity'].upper()} {issue['code']} {where}: {issue['message']}")
    for change in report["text_changes"]:
        for line in change["removed"]:
            print(f"  p{change['page']} - {line}")
        for line in change["added"]:
            print(f"  p{change['page']} + {line}")
    for change in report["font_changes"]:
        print(f"  p{change['page']} fonts added {change['added']} removed {change['removed']}")
    print(f"  pages that render differently: {summary['pixel_changed_pages']}")


def fields_command(args: argparse.Namespace) -> None:
    source = _resolve(args.pdf)
    report_path = _report_path(args.json, source)
    with _open(source) as doc:
        specs, settings = field_contract(doc), form_settings(doc)
    print(f"htmlpdf form fields: {source}")
    _print_contract(specs)
    if report_path:
        write_json(report_path, {"schema_version": SCHEMA_VERSION, "pdf": str(source),
                                         "form_settings": settings, "fields": [spec.as_dict() for spec in specs]})


def edit_text_command(args: argparse.Namespace) -> None:
    source = _resolve(args.pdf)
    fontfile = _resolve(args.fontfile) if args.fontfile else None
    if fontfile is not None and not fontfile.is_file():
        raise FormError(f"no such font file {fontfile}")
    output = None if args.dry_run else _output(source, args.output)
    if output:
        _different(output, source, *([fontfile] if fontfile else []))
    report_path = _report_path(args.report_json, source, *([output] if output else []), *([fontfile] if fontfile else []))
    with _open(source) as doc:
        edit = edit_text(doc, args.page, args.find, args.replace, fontfile=fontfile)
        print(f"htmlpdf form edit-text: {source} p{edit.page}")
        print(f"  {edit.old_line!r} → {edit.new_line!r} at {edit.origin}, {edit.font_size:g}pt")
        print(f"  font: {edit.note}")
        if output is None:
            print("  dry run: nothing written")
            return
        protected = tuple(p for p in (source, output, report_path, fontfile) if p is not None)
        with _candidate(doc, output, preview=args.preview != "none", protected=protected, report=report_path) as candidate:
            with _open(source) as old, _open(candidate) as new:
                report = compare_forms(old, new)
            if report["summary"]["errors"]:
                _print_compare(report)
                raise SystemExit(2)
            report.update({"old": str(source), "new": str(output), "edit": edit.as_dict()})
            if report_path:
                write_json(report_path, report)
            _previews(output, args.preview, args.dpi, [edit.page], candidate=candidate)
    print(f"  wrote {output}")
    _print_compare(report)


def compare_command(args: argparse.Namespace) -> None:
    old_path, new_path = _resolve(args.old), _resolve(args.new)
    report_path = _report_path(args.report_json, old_path, new_path)
    if args.preview != "none":
        validate_form_preview(new_path, tuple(p for p in (old_path, new_path, report_path) if p is not None))
    with _open(old_path) as old, _open(new_path) as new:
        report = compare_forms(old, new)
    report.update({"old": str(old_path), "new": str(new_path)})
    print(f"htmlpdf form compare: {old_path} → {new_path}")
    _print_compare(report)
    if report_path:
        write_json(report_path, report)
    summary = report["summary"]
    _previews(new_path, args.preview, args.dpi, sorted(set(summary["pixel_changed_pages"]) | set(summary["text_changed_pages"])))
    if args.strict and summary["errors"]:
        raise SystemExit(2)


def fill_command(args: argparse.Namespace) -> None:
    source = _resolve(args.pdf)
    values_path = _resolve(args.values)
    if not values_path.is_file():
        raise FormError(f"no such values file {values_path}")
    values = json.loads(values_path.read_text(encoding="utf-8"))
    if not isinstance(values, dict):
        raise FormError("the values file must be a JSON object of field name to value")
    output = _output(source, args.output)
    _different(output, source, values_path)
    with _open(source) as doc:
        pages = fill_form(doc, values, read_only=args.read_only)
        appearances = None
        if args.flatten:
            problems = verify_fill(doc, values, read_only=args.read_only, flattened=False)
            if problems:
                raise FormError("; ".join(problems))
            appearances = capture_flattened_widgets(doc, values)
            doc.bake(annots=False, widgets=True)
        with _candidate(doc, output, preview=args.preview != "none", protected=(source, values_path, output)) as candidate:
            with _open(candidate) as result:
                problems = verify_fill(result, values, read_only=args.read_only, flattened=args.flatten, appearances=appearances)
            if problems:
                for problem in problems:
                    print(f"  ERROR fill_not_applied: {problem}")
                raise SystemExit(2)
            _previews(output, args.preview, args.dpi, pages, candidate=candidate)
    state = "flattened" if args.flatten else ("read-only" if args.read_only else "editable")
    print(f"htmlpdf form fill: {source} → {output}")
    print(f"  {len(values)} fields filled ({state}) on pages {pages}")


def _positive(text: str) -> int:
    value = int(text)
    if value < 1:
        raise argparse.ArgumentTypeError("must be a positive integer")
    return value


def register(sub: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    form = sub.add_parser("form", help="inspect, edit, compare or fill an existing fillable PDF")
    actions = form.add_subparsers(dest="form_command", required=True)

    fields = actions.add_parser("fields", help="list every field: name, type, page, position, flags, structure")
    fields.add_argument("pdf")
    fields.add_argument("--json", help="write the field contract as JSON")
    fields.set_defaults(func=fields_command)

    edit = actions.add_parser("edit-text", help="rewrite one line of page text, keeping every form field")
    edit.add_argument("pdf")
    edit.add_argument("-o", "--output", help="edited PDF (required unless --dry-run)")
    edit.add_argument("--page", type=_positive, required=True, help="1-based page number")
    edit.add_argument("--find", required=True, help="text that occurs once on the page")
    edit.add_argument("--replace", required=True, help="replacement text (may be empty)")
    edit.add_argument("--fontfile", help="TrueType/OpenType file with the exact face, embedded as a subset")
    edit.add_argument("--dry-run", action="store_true", help="show the edit without writing")
    edit.set_defaults(func=edit_text_command)

    compare = actions.add_parser("compare", help="field-contract, text, font and rendering differences")
    compare.add_argument("old")
    compare.add_argument("new")
    compare.add_argument("--strict", action="store_true", help="exit 2 when the field contract changed")
    compare.set_defaults(func=compare_command)

    fill = actions.add_parser("fill", help="fill fields from a JSON object and read every value back")
    fill.add_argument("pdf")
    fill.add_argument("values", help="JSON object: field name → text, or true/false for checkboxes")
    fill.add_argument("-o", "--output", required=True)
    fill.add_argument("--read-only", action="store_true", help="mark filled fields read-only")
    fill.add_argument("--flatten", action="store_true", help="turn fields into page content")
    fill.set_defaults(func=fill_command)

    for command in (edit, compare):
        command.add_argument("--report-json", help="write the comparison as JSON")
    for command in (edit, compare, fill):
        command.add_argument("--preview", default="auto", help="pages to render: auto (affected pages) | none | 1,3-4 | all")
        command.add_argument("--dpi", type=_positive, default=110)
