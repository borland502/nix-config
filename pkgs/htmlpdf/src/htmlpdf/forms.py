"""Fillable PDF forms: field contracts, line edits, comparison and filling.

These functions work on PDFs that already exist. Chrome prints HTML inputs as
flat drawings, so htmlpdf does not create form fields from HTML.

PyMuPDF 2.x detaches a widget whose page object was garbage-collected: always
bind the page (``for page in doc`` or ``page = doc[n]``) before ``page.widgets()``.
"""

from __future__ import annotations

import difflib
import hashlib
import re
import unicodedata
from collections import Counter
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

import pymupdf

SCHEMA_VERSION = 1


class FormError(Exception):
    """A form operation that cannot be done safely. Nothing has been written."""


@dataclass(frozen=True)
class FieldSpec:
    """One widget as a form's consumers see it."""

    page: int
    name: str
    type: str
    rect: tuple[float, float, float, float]
    flags: int
    structure: str
    max_len: int
    choices: tuple[str, ...]
    on_state: str
    value: str
    text_font: str
    text_fontsize: float

    def as_dict(self) -> dict[str, Any]:
        data = asdict(self)
        data["rect"] = list(self.rect)
        data["choices"] = list(self.choices)
        return data


def normalize_text(text: str) -> str:
    return re.sub(r"\s+", " ", unicodedata.normalize("NFKC", text)).strip()


def page_lines(page: pymupdf.Page) -> list[str]:
    """Visible text lines in reading order, whitespace-normalized."""
    lines = (normalize_text(raw) for raw in page.get_text("text", sort=True).splitlines())
    return [line for line in lines if line]


def field_xref(doc: pymupdf.Document, widget: pymupdf.Widget) -> int:
    """The dictionary that owns the field's name and flags.

    A combined field-widget (Adobe forms, PyMuPDF 1.x) carries its own /T. A kid
    widget (PyMuPDF 2.x) has no /T and inherits the field from its /Parent.
    """
    if doc.xref_get_key(widget.xref, "T")[0] == "null":
        kind, parent = doc.xref_get_key(widget.xref, "Parent")
        if kind == "xref":
            return int(parent.split()[0])
    return widget.xref


def field_flags(doc: pymupdf.Document, widget: pymupdf.Widget) -> int:
    xref = field_xref(doc, widget)
    seen: set[int] = set()
    while xref not in seen:
        seen.add(xref)
        kind, value = doc.xref_get_key(xref, "Ff")
        if kind == "int":
            return int(value)
        kind, parent = doc.xref_get_key(xref, "Parent")
        if kind != "xref":
            return 0
        xref = int(parent.split()[0])
    raise FormError("cycle in field ancestry while resolving flags")


def _rect(rect: pymupdf.Rect) -> tuple[float, float, float, float]:
    return (round(rect.x0, 2), round(rect.y0, 2), round(rect.x1, 2), round(rect.y1, 2))


def _on_state(widget: pymupdf.Widget) -> str:
    if widget.field_type not in (pymupdf.PDF_WIDGET_TYPE_CHECKBOX, pymupdf.PDF_WIDGET_TYPE_RADIOBUTTON):
        return ""
    state = widget.on_state()
    return "" if state in (None, False) else str(state)


def field_contract(doc: pymupdf.Document) -> list[FieldSpec]:
    """Every widget, in page then annotation order: what a form's consumers depend on."""
    specs: list[FieldSpec] = []
    for index in range(doc.page_count):
        page = doc[index]
        for widget in page.widgets():
            specs.append(
                FieldSpec(
                    page=index + 1,
                    name=widget.field_name or "",
                    type=widget.field_type_string,
                    rect=_rect(widget.rect),
                    flags=field_flags(doc, widget),
                    structure="combined" if field_xref(doc, widget) == widget.xref else "kid",
                    max_len=int(widget.text_maxlen or 0),
                    choices=tuple(str(choice) for choice in widget.choice_values or ()),
                    on_state=_on_state(widget),
                    value="" if widget.field_value is None else str(widget.field_value),
                    text_font=widget.text_font or "",
                    text_fontsize=float(widget.text_fontsize or 0),
                )
            )
    return specs


def _xrefs(doc: pymupdf.Document, kind: str, value: str) -> list[int]:
    if kind == "xref":
        value = doc.xref_object(int(value.split()[0]), compressed=True)
        kind = "array"
    return [int(number) for number in re.findall(r"(\d+) \d+ R", value)] if kind == "array" else []


def form_settings(doc: pymupdf.Document) -> dict[str, Any]:
    """Form-wide settings and the top-level field order (what PDFBox's getFields() returns)."""
    catalog = doc.pdf_catalog()
    roots = _xrefs(doc, *doc.xref_get_key(catalog, "AcroForm/Fields"))
    # Page and widget positions identify terminal widgets across PDF compaction.
    widgets = {}
    for page_index in range(doc.page_count):
        page = doc[page_index]
        for widget_index, widget in enumerate(page.widgets()):
            widgets[widget.xref] = (page_index + 1, widget_index)
    tree: list[dict[str, Any]] = []
    pending: list[tuple[int, int | None]] = [(xref, None) for xref in reversed(roots)]
    seen: set[int] = set()
    while pending:
        xref, parent = pending.pop()
        if xref in seen:
            raise FormError("form field tree contains a repeated reference")
        seen.add(xref)
        kind, title = doc.xref_get_key(xref, "T")
        node = len(tree)
        tree.append({"name": title if kind == "string" else "", "parent": parent, "widget": widgets.get(xref)})
        kids = _xrefs(doc, *doc.xref_get_key(xref, "Kids"))
        pending.extend((child, node) for child in reversed(kids))
    return {
        "fields": [entry["name"] for entry in tree if entry["parent"] is None],
        "field_tree": tree,
        "need_appearances": doc.xref_get_key(catalog, "AcroForm/NeedAppearances")[1],
        "sig_flags": doc.xref_get_key(catalog, "AcroForm/SigFlags")[1],
        "default_appearance": doc.xref_get_key(catalog, "AcroForm/DA")[1],
    }


STAND_IN_FONTS = {
    "serif": ("tiro", "tibo", "tiit", "tibi"),
    "sans": ("helv", "hebo", "heit", "hebi"),
    "mono": ("cour", "cobo", "coit", "cobi"),
}
STAND_IN_NAMES = {
    "tiro": "Times-Roman", "tibo": "Times-Bold", "tiit": "Times-Italic", "tibi": "Times-BoldItalic",
    "helv": "Helvetica", "hebo": "Helvetica-Bold", "heit": "Helvetica-Oblique", "hebi": "Helvetica-BoldOblique",
    "cour": "Courier", "cobo": "Courier-Bold", "coit": "Courier-Oblique", "cobi": "Courier-BoldOblique",
}
EDIT_FONT = "HtmlpdfEdit"


@dataclass(frozen=True)
class TextEdit:
    page: int
    old_line: str
    new_line: str
    origin: tuple[float, float]
    font_size: float
    source_font: str
    font_used: str
    note: str

    def as_dict(self) -> dict[str, Any]:
        return asdict(self)


def stand_in_font(font_name: str, flags: int) -> str:
    """The standard-14 font closest to a span's font (embedded subsets cannot be reused)."""
    name = font_name.split("+", 1)[-1].casefold()
    if flags & 8 or re.search(r"mono|courier|consol|menlo", name):
        family = "mono"
    elif flags & 4 or (re.search(r"times|serif|georgia|garamond|cambria|minion|book", name) and "sans" not in name):
        family = "serif"
    else:
        family = "sans"
    bold = bool(flags & 16) or "bold" in name
    italic = bool(flags & 2) or bool(re.search(r"italic|oblique", name))
    return STAND_IN_FONTS[family][int(bold) + 2 * int(italic)]


def _line_at(page: pymupdf.Page, hit: pymupdf.Rect) -> dict[str, Any]:
    center = pymupdf.Point((hit.x0 + hit.x1) / 2, (hit.y0 + hit.y1) / 2)
    for block in page.get_text("dict")["blocks"]:
        for line in block.get("lines", []):
            if pymupdf.Rect(line["bbox"]).contains(center):
                return line
    raise FormError("the match is not inside a text line")


def _rgb(color: int) -> tuple[float, float, float]:
    return ((color >> 16) & 255) / 255, ((color >> 8) & 255) / 255, (color & 255) / 255


def edit_text(
    doc: pymupdf.Document, page_number: int, find: str, replace: str, *, fontfile: Path | None = None
) -> TextEdit:
    """Replace ``find`` within its line on one page, keeping every form field.

    The whole line is removed and redrawn from its original origin, so removing a
    leading word re-aligns the rest of the line instead of leaving a gap. Refuses
    ambiguous matches, mixed-style lines, lines touching a field, and any edit that
    would change other text on the page.
    """
    if not 1 <= page_number <= doc.page_count:
        raise FormError(f"page {page_number} is outside 1-{doc.page_count}")
    wanted = normalize_text(find)
    if not wanted:
        raise FormError("--find must contain visible text")
    page = doc[page_number - 1]
    if any(annot.type[0] == pymupdf.PDF_ANNOT_REDACT for annot in (page.annots() or ())):
        raise FormError("page contains a pending redaction")
    hits = page.search_for(find)
    if len(hits) != 1:
        raise FormError(f"expected one match for {find!r} on page {page_number}, found {len(hits)}; use a longer --find")
    line = _line_at(page, hits[0])
    if tuple(line["dir"]) != (1.0, 0.0):
        raise FormError("rotated or vertical text is not supported")
    spans = [span for span in line["spans"] if span["text"].strip()]
    if len({(span["font"], round(span["size"], 2), span["color"]) for span in spans}) != 1:
        raise FormError("the line mixes fonts, sizes or colors; edit-text rewrites single-style lines only")
    old_line = normalize_text("".join(span["text"] for span in line["spans"]))
    if old_line.count(wanted) != 1:
        raise FormError(f"{find!r} must occur once in its line {old_line!r}")
    new_line = normalize_text(old_line.replace(wanted, normalize_text(replace), 1))
    line_rect = pymupdf.Rect(line["bbox"])
    for widget in page.widgets():
        if (line_rect + (-1, -1, 1, 1)).intersects(widget.rect):
            raise FormError(f"the line overlaps form field {widget.field_name!r}; edit-text does not redraw text under fields")

    span = spans[0]
    origin = (round(float(span["origin"][0]), 2), round(float(span["origin"][1]), 2))
    size = float(span["size"])
    if fontfile is not None:
        font = pymupdf.Font(fontfile=str(fontfile))
        missing = sorted({char for char in new_line if not font.has_glyph(ord(char))})
        if missing:
            raise FormError(f"{fontfile.name} has no glyphs for {''.join(missing)!r}")
        fontname, font_used = EDIT_FONT, fontfile.name
        note = f"{fontfile.name}, embedded as a subset, in place of {span['font']}"
    else:
        fontname = stand_in_font(span["font"], int(span["flags"]))
        font = pymupdf.Font(fontname)
        font_used = STAND_IN_NAMES[fontname]
        note = f"standard font {font_used} stands in for {span['font']}; pass --fontfile for the exact face"
    if origin[0] + font.text_length(new_line, fontsize=size) > page.rect.x1:
        raise FormError(f"{new_line!r} would run past the right edge of page {page_number}")
    replacement_rect = pymupdf.Rect(line_rect.x0, line_rect.y0, origin[0] + font.text_length(new_line, fontsize=size), line_rect.y1)
    for widget in page.widgets():
        if (replacement_rect + (-1, -1, 1, 1)).intersects(widget.rect):
            raise FormError(f"the replacement overlaps form field {widget.field_name!r}")

    # Link rectangles include page rotation. Text and redactions use unrotated coordinates.
    link_bounds = line_rect * page.rotation_matrix
    if any(pymupdf.Rect(link["from"]).intersects(link_bounds) for link in page.get_links()):
        raise FormError("the edited line overlaps a link")
    before = Counter(page_lines(page))
    page.add_redact_annot(line_rect)
    page.apply_redactions(
        images=pymupdf.PDF_REDACT_IMAGE_NONE,
        graphics=pymupdf.PDF_REDACT_LINE_ART_NONE,
        text=pymupdf.PDF_REDACT_TEXT_REMOVE,
    )
    if new_line:
        page.insert_text(
            origin,
            new_line,
            fontname=fontname,
            fontfile=str(fontfile) if fontfile is not None else None,
            fontsize=size,
            color=_rgb(int(span["color"])),
        )
    if fontfile is not None:
        doc.subset_fonts()
    after = Counter(page_lines(page))
    if before - after != Counter([old_line]) or after - before != (Counter([new_line]) if new_line else Counter()):
        raise FormError(
            f"the edit would change other text on page {page_number}: "
            f"removed {sorted((before - after).elements())}, added {sorted((after - before).elements())}"
        )
    return TextEdit(page_number, old_line, new_line, origin, size, span["font"], font_used, note)


RECT_TOLERANCE = 0.5  # points
CONTRACT_PROPERTIES = ("type", "page", "flags", "structure", "max_len", "choices", "on_state")


def _keyed(specs: list[FieldSpec]) -> dict[tuple[str, int], FieldSpec]:
    seen: dict[str, int] = {}
    keyed: dict[tuple[str, int], FieldSpec] = {}
    for spec in specs:
        index = seen.get(spec.name, 0)
        seen[spec.name] = index + 1
        keyed[(spec.name, index)] = spec
    return keyed


def _label(key: tuple[str, int]) -> str:
    name, index = key
    return repr(name) if index == 0 else f"{name!r} (widget {index + 1})"


def _font_names(page: pymupdf.Page) -> set[str]:
    return {entry[3].split("+", 1)[-1] for entry in page.get_fonts(full=True)}


def _page_digest(page: pymupdf.Page) -> str:
    return hashlib.sha256(page.get_pixmap(dpi=72).samples).hexdigest()


def compare_forms(old: pymupdf.Document, new: pymupdf.Document) -> dict[str, Any]:
    """Contract errors (anything a form's consumers could notice) plus text, font and render changes."""
    issues: list[dict[str, Any]] = []

    def issue(code: str, severity: str, message: str, page: int | None = None) -> None:
        issues.append({"code": code, "severity": severity, "page": page, "message": message})

    if old.page_count != new.page_count:
        issue("page_count_changed", "error", f"{old.page_count} pages became {new.page_count}")
    shared_pages = range(min(old.page_count, new.page_count))
    for number in shared_pages:
        if old[number].rect != new[number].rect:
            issue("page_size_changed", "error", f"{tuple(old[number].rect)} became {tuple(new[number].rect)}", number + 1)
        for box in ("cropbox", "mediabox"):
            if getattr(old[number], box) != getattr(new[number], box):
                issue(f"page_{box}_changed", "error", f"{box} changed", number + 1)
        if old[number].rotation != new[number].rotation:
            issue("page_rotation_changed", "error", "page rotation changed", number + 1)

    before, after = field_contract(old), field_contract(new)
    old_keyed, new_keyed = _keyed(before), _keyed(after)
    for key in sorted(old_keyed.keys() - new_keyed.keys()):
        issue("field_missing", "error", f"field {_label(key)} is gone", old_keyed[key].page)
    for key in sorted(new_keyed.keys() - old_keyed.keys()):
        issue("field_added", "error", f"field {_label(key)} is new", new_keyed[key].page)
    for key in sorted(old_keyed.keys() & new_keyed.keys()):
        was, now = old_keyed[key], new_keyed[key]
        for prop in CONTRACT_PROPERTIES:
            if getattr(was, prop) != getattr(now, prop):
                issue(f"field_{prop}_changed", "error",
                      f"field {_label(key)} {prop} {getattr(was, prop)!r} became {getattr(now, prop)!r}", now.page)
        if max(abs(a - b) for a, b in zip(was.rect, now.rect)) > RECT_TOLERANCE:
            issue("field_moved", "error", f"field {_label(key)} moved from {list(was.rect)} to {list(now.rect)}", now.page)
        if (was.text_font, was.text_fontsize) != (now.text_font, now.text_fontsize):
            issue("field_appearance_changed", "warning",
                  f"field {_label(key)} text font {was.text_font} {was.text_fontsize:g} became {now.text_font} {now.text_fontsize:g}",
                  now.page)
        if was.value != now.value:
            issue("field_value_changed", "warning", f"field {_label(key)} value {was.value!r} became {now.value!r}", now.page)
    if old_keyed.keys() == new_keyed.keys() and [spec.name for spec in before] != [spec.name for spec in after]:
        issue("field_order_changed", "error", "widgets are in a different order; consumers that read fields by position break")
    old_settings, new_settings = form_settings(old), form_settings(new)
    if old_settings["fields"] != new_settings["fields"] and sorted(old_settings["fields"]) == sorted(new_settings["fields"]):
        issue("form_field_order_changed", "error", "the form's top-level field list is in a different order")
    elif old_settings["fields"] != new_settings["fields"]:
        issue("form_fields_changed", "error", "the form's top-level field list changed")
    elif old_settings["field_tree"] != new_settings["field_tree"]:
        issue("field_tree_changed", "error", "field hierarchy or widget associations changed")
    for setting in ("need_appearances", "sig_flags", "default_appearance"):
        if old_settings[setting] != new_settings[setting]:
            issue("form_setting_changed", "warning", f"{setting} {old_settings[setting]!r} became {new_settings[setting]!r}")

    text_changes: list[dict[str, Any]] = []
    font_changes: list[dict[str, Any]] = []
    pixel_changes: list[int] = []
    for number in shared_pages:
        old_page, new_page = old[number], new[number]
        old_lines, new_lines = page_lines(old_page), page_lines(new_page)
        if old_lines != new_lines:
            diff = list(difflib.unified_diff(old_lines, new_lines, lineterm="", n=0))[2:]
            text_changes.append({
                "page": number + 1,
                "removed": [line[1:] for line in diff if line.startswith("-")],
                "added": [line[1:] for line in diff if line.startswith("+")],
            })
        old_fonts, new_fonts = _font_names(old_page), _font_names(new_page)
        if old_fonts != new_fonts:
            font_changes.append({"page": number + 1, "added": sorted(new_fonts - old_fonts), "removed": sorted(old_fonts - new_fonts)})
        if _page_digest(old_page) != _page_digest(new_page):
            pixel_changes.append(number + 1)

    issues.sort(key=lambda item: (item["severity"] != "error", item["page"] or 0, item["code"]))
    errors = sum(1 for item in issues if item["severity"] == "error")
    return {
        "schema_version": SCHEMA_VERSION,
        "summary": {
            "errors": errors,
            "warnings": len(issues) - errors,
            "fields": len(after),
            "text_changed_pages": [change["page"] for change in text_changes],
            "pixel_changed_pages": pixel_changes,
        },
        "issues": issues,
        "text_changes": text_changes,
        "font_changes": font_changes,
        "form_settings": {"old": old_settings, "new": new_settings},
        "fields": [spec.as_dict() for spec in after],
    }


def _set_read_only(doc: pymupdf.Document, widget: pymupdf.Widget) -> None:
    # PDFBox's isReadOnly() reads the field, which is the widget's /Parent for 2.x-built fields.
    doc.xref_set_key(field_xref(doc, widget), "Ff", str(field_flags(doc, widget) | pymupdf.PDF_FIELD_IS_READ_ONLY))


def fill_form(doc: pymupdf.Document, values: dict[str, Any], *, read_only: bool = False) -> list[int]:
    """Validate every value first, then set them all. Returns the 1-based pages touched."""
    fields = doc.get_form_fields()
    info = {name: fields.field_info(name) for name in fields.field_names()}
    unknown = sorted(set(values) - info.keys())
    if unknown:
        raise FormError(f"no fields named {unknown}; the form has {sorted(info)}")
    for name, value in values.items():
        kind = info[name]["type"]
        if kind == "signature":
            raise FormError(f"{name!r} is a signature field; fill does not sign")
        if kind not in {"text", "checkbox", "choice"}:
            raise FormError(f"field {name!r} has unsupported type {kind!r}")
        if kind == "checkbox":
            if not isinstance(value, bool):
                raise FormError(f"checkbox {name!r} takes true or false")
        elif isinstance(value, bool) or not isinstance(value, (str, int, float)):
            raise FormError(f"field {name!r} takes text, not {value!r}")
        choices = [str(choice) for choice in info[name].get("choices") or []]
        if choices and str(value) not in choices:
            raise FormError(f"{value!r} is not one of {name!r}'s choices {choices}")
    for name, value in values.items():
        fields.set_value(name, value if isinstance(value, bool) else str(value))
    pages: set[int] = set()
    for index in range(doc.page_count):
        page = doc[index]
        for widget in page.widgets():
            if widget.field_name in values:
                pages.add(index + 1)
                if read_only:
                    _set_read_only(doc, widget)
    return sorted(pages)


def capture_flattened_widgets(doc: pymupdf.Document, values: dict[str, Any]) -> list[tuple[str, int, tuple[float, ...], bytes]]:
    """Capture each affected widget's rendered appearance before baking."""
    captured = []
    for index in range(doc.page_count):
        page = doc[index]
        for widget in page.widgets():
            if widget.field_name in values:
                kind, flags = doc.xref_get_key(widget.xref, "F")
                if kind == "int" and int(flags) & (1 | 2 | 32):
                    raise FormError(f"cannot flatten hidden or invisible field {widget.field_name!r}")
                rect = tuple(widget.rect)
                clip = widget.rect * page.rotation_matrix
                if clip.is_empty or not page.rect.contains(clip):
                    raise FormError(f"cannot flatten field {widget.field_name!r} outside the page")
                pixels = page.get_pixmap(clip=clip, alpha=False).samples
                if not pixels:
                    raise FormError(f"cannot flatten field {widget.field_name!r} with an empty appearance")
                captured.append((widget.field_name, index, rect, pixels))
    return captured


def verify_fill(doc: pymupdf.Document, values: dict[str, Any], *, read_only: bool, flattened: bool,
                appearances: list[tuple[str, int, tuple[float, ...], bytes]] | None = None) -> list[str]:
    """Read a saved form back. Every value must be canonical; flattened values must be page content."""
    problems: list[str] = []
    if flattened:
        if any(True for index in range(doc.page_count) for _ in doc[index].widgets()):
            problems.append("form fields remain after flattening")
        if appearances is not None:
            for name, index, rect, pixels in appearances:
                if (index >= doc.page_count or not pixels or
                    (clip := pymupdf.Rect(rect) * doc[index].rotation_matrix).is_empty or
                    not doc[index].rect.contains(clip) or
                    doc[index].get_pixmap(clip=clip, alpha=False).samples != pixels):
                    problems.append(f"{name!r} appearance differs after flattening on page {index + 1}")
                elif not isinstance(values[name], bool) and normalize_text(str(values[name])):
                    text = normalize_text(doc[index].get_text("text", clip=pymupdf.Rect(rect)))
                    if normalize_text(str(values[name])) not in text:
                        problems.append(f"{name!r} value is not present in its flattened region on page {index + 1}")
            return problems
        problems.append("widget appearances were not captured before flattening")
        return problems
    fields = doc.get_form_fields()
    names = set(fields.field_names())
    for name, expected in values.items():
        if name not in names:
            problems.append(f"{name!r} is missing after saving")
            continue
        actual = fields.field_info(name)["value"]
        if isinstance(expected, bool):
            matches = (str(actual) not in {"Off", "", "None", "False"}) == expected
        else:
            matches = str(actual) == str(expected)
        if not matches:
            problems.append(f"{name!r} reads back {actual!r}, expected {expected!r}")
    if read_only:
        for index in range(doc.page_count):
            page = doc[index]
            for widget in page.widgets():
                if widget.field_name in values and not field_flags(doc, widget) & pymupdf.PDF_FIELD_IS_READ_ONLY:
                    problems.append(f"{widget.field_name!r} is not read-only")
    return problems
