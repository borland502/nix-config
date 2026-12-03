"""Synthetic fillable forms for tests. Real documents never belong in this public repository."""

from __future__ import annotations

from pathlib import Path

import pymupdf

FIELD_NAMES = ("signedDate", "printName", "agree", "signerSignature")
FIELDS = (
    (pymupdf.PDF_WIDGET_TYPE_TEXT, "signedDate", (230, 147, 400, 162)),
    (pymupdf.PDF_WIDGET_TYPE_TEXT, "printName", (120, 287, 360, 302)),
    (pymupdf.PDF_WIDGET_TYPE_CHECKBOX, "agree", (120, 318, 132, 330)),
    (pymupdf.PDF_WIDGET_TYPE_SIGNATURE, "signerSignature", (120, 350, 360, 368)),
)
LINES = (
    ((72, 120), "FOR THE ORGANIZATION"),
    ((72, 160), "By: ______________________ Date:"),
    ((90, 200), "Interim Manager"),
    ((90, 216), "Example Programs Group"),
    ((72, 300), "Name:"),
    ((72, 330), "Agree:"),
)


def build_form(path: Path, *, reverse_fields: bool = False) -> Path:
    """A two-page agreement whose second page holds the signature block and the fields."""
    doc = pymupdf.open()
    cover = doc.new_page(width=612, height=792)
    cover.insert_text((72, 90), "Sample agreement", fontname="tibo", fontsize=14)
    cover.insert_text((72, 120), "Terms continue on the next page.", fontname="tiro", fontsize=12)
    page = doc.new_page(width=612, height=792)
    for origin, text in LINES:
        page.insert_text(origin, text, fontname="tiro", fontsize=12)
    for kind, name, rect in tuple(reversed(FIELDS)) if reverse_fields else FIELDS:
        widget = pymupdf.Widget()
        widget.field_type = kind
        widget.field_name = name
        widget.rect = pymupdf.Rect(rect)
        page.add_widget(widget)
    doc.save(path, garbage=3, deflate=True)
    doc.close()
    return path
