"""Atomic writes and review previews shared by conversion, reporting and form commands."""

from __future__ import annotations

import json
import hashlib
import os
import re
import shutil
import tempfile
from collections.abc import Iterator
from contextlib import contextmanager, nullcontext
from pathlib import Path

import pymupdf


def validate_form_preview(pdf_path: Path, protected: tuple[Path, ...]) -> None:
    """Reject preview replacement unless it is an intact htmlpdf preview."""
    out_dir = pdf_path.with_name(f"{pdf_path.stem}-preview")
    resolved = out_dir.resolve()
    for path in protected:
        if path == out_dir or out_dir in path.parents or path == resolved or resolved in path.parents:
            raise ValueError("preview directory conflicts with a protected path")
    if out_dir.is_symlink():
        target = out_dir.resolve()
        if (target.parent != out_dir.parent or not target.name.startswith(f".{out_dir.name}-")
                or not target.is_dir()):
            raise ValueError("preview destination is not an htmlpdf preview")
        marker = target / ".htmlpdf-preview.json"
        if not marker.exists():
            # Before ownership manifests, mkdtemp used exactly eight random characters.
            entries = list(target.iterdir())
            if (os.readlink(out_dir) != target.name
                    or not re.fullmatch(re.escape(f".{out_dir.name}-") + r"[a-z0-9_]{8}", target.name)
                    or not entries
                    or not all(p.is_file() and not p.is_symlink() and
                               (re.fullmatch(r"page-\d{2,}\.png", p.name) or p.name in {"manifest.json", "contact-sheet.png"})
                               for p in entries)):
                raise ValueError("preview destination is not an htmlpdf preview")
            return
        try:
            manifest = json.loads((target / ".htmlpdf-preview.json").read_text())
            files = {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in target.iterdir()
                     if p.name != ".htmlpdf-preview.json" and p.is_file() and not p.is_symlink()}
            if (manifest != files or any(p.is_symlink() or not p.is_file() for p in target.iterdir())):
                raise ValueError("preview destination contains unowned files")
        except (OSError, json.JSONDecodeError) as error:
            raise ValueError("preview destination is not an htmlpdf preview") from error
    elif out_dir.exists():
        raise ValueError("preview destination is not an htmlpdf preview")


def save_pdf_atomically(doc: pymupdf.Document, output: Path) -> None:
    descriptor, temporary_name = tempfile.mkstemp(
        prefix=f".{output.stem}.htmlpdf-",
        suffix=output.suffix,
        dir=output.parent,
    )
    temporary = Path(temporary_name)
    try:
        os.close(descriptor)
        temporary.unlink()
        doc.save(temporary, garbage=3, deflate=True)
        os.replace(temporary, output)
    finally:
        temporary.unlink(missing_ok=True)


def write_json(output: Path, value: dict) -> None:
    output.parent.mkdir(parents=True, exist_ok=True)
    handle, name = tempfile.mkstemp(prefix=f".{output.name}-", dir=output.parent)
    try:
        with os.fdopen(handle, "w", encoding="utf-8") as stream:
            json.dump(value, stream, indent=2, ensure_ascii=False)
            stream.write("\n")
        os.replace(name, output)
    finally:
        Path(name).unlink(missing_ok=True)


@contextmanager
def preview_directory_lock(out_dir: Path) -> Iterator[None]:
    import fcntl

    lock_path = out_dir.with_name(f".{out_dir.name}.lock")
    with lock_path.open("a", encoding="utf-8") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        try:
            yield
        finally:
            fcntl.flock(lock, fcntl.LOCK_UN)


def save_previews_atomically(
    _document: pymupdf.Document, pdf_path: Path, pages: list[int], dpi: int, *, lock_held: bool = False, extras=None,
    source_path: Path | None = None, preserve_unmarked: bool = False,
) -> Path:
    """Render and publish previews from the PDF state protected by its output lock.

    ``_document`` is deliberately not reused: it may be an older snapshot whose
    path a concurrent converter has atomically replaced.
    """
    out_dir = pdf_path.with_name(f"{pdf_path.stem}-preview")
    staged: Path | None = None
    link: Path | None = None
    published = False
    previous: Path | None = None
    try:
        lock = nullcontext() if lock_held else preview_directory_lock(out_dir)
        with lock:
            staged = Path(tempfile.mkdtemp(prefix=f".{out_dir.name}-", dir=out_dir.parent))
            link = staged.with_name(f"{staged.name}-link")
            current_document = pymupdf.open(source_path or pdf_path)
            try:
                for number in pages:
                    current_document[number - 1].get_pixmap(dpi=dpi).save(staged / f"page-{number:02d}.png")
                if extras:
                    extras(current_document, staged)
            finally:
                current_document.close()

            manifest = {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in staged.iterdir() if p.is_file()}
            (staged / ".htmlpdf-preview.json").write_text(json.dumps(manifest), encoding="utf-8")

            os.symlink(staged.name, link)
            if out_dir.exists() and not out_dir.is_symlink():
                previous = Path(tempfile.mkdtemp(prefix=f".{out_dir.name}-previous-", dir=out_dir.parent))
                previous.rmdir()
                os.replace(out_dir, previous)
            elif out_dir.is_symlink():
                candidate = out_dir.resolve()
                if (candidate.parent == out_dir.parent and candidate.name.startswith(f".{out_dir.name}-")
                        and not (preserve_unmarked and not (candidate / ".htmlpdf-preview.json").is_file())):
                    previous = candidate
            try:
                os.replace(link, out_dir)
            except OSError:
                if previous and previous.exists() and not out_dir.exists():
                    os.replace(previous, out_dir)
                raise
            published = True
    finally:
        if link:
            link.unlink(missing_ok=True)
        if staged and not published:
            shutil.rmtree(staged, ignore_errors=True)
    # A form transaction retires the old generation after publishing its PDF.
    if previous and source_path is None:
        shutil.rmtree(previous, ignore_errors=True)
    return out_dir


def parse_pages(spec: str, count: int) -> list[int]:
    if spec in ("", "none"):
        return []
    if spec == "all":
        return list(range(1, count + 1))
    pages: list[int] = []
    for part in spec.split(","):
        if "-" in part:
            start, end = part.split("-", 1)
            pages.extend(range(int(start), int(end) + 1))
        elif part.strip():
            pages.append(int(part))
    return [p for p in pages if 1 <= p <= count]
