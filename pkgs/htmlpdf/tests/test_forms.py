import re

import pymupdf
import pytest

from form_samples import FIELD_NAMES, build_form
from htmlpdf.forms import FormError, compare_forms, edit_text, field_contract, fill_form, form_settings, page_lines, stand_in_font, verify_fill


def test_field_contract_lists_every_widget_in_page_and_annotation_order(tmp_path):
    with pymupdf.open(build_form(tmp_path / "form.pdf")) as doc:
        contract = field_contract(doc)
    assert [spec.name for spec in contract] == list(FIELD_NAMES)
    assert [spec.type for spec in contract] == ["Text", "Text", "CheckBox", "Signature"]
    assert {spec.page for spec in contract} == {2}
    assert contract[0].rect == (230.0, 147.0, 400.0, 162.0)
    assert {spec.structure for spec in contract} == {"kid"}  # PyMuPDF 2.x: parent field + kid widget
    assert contract[2].on_state == "Yes"
    assert all(spec.flags == 0 for spec in contract)


def test_form_settings_reads_the_top_level_field_order(tmp_path):
    with pymupdf.open(build_form(tmp_path / "form.pdf", reverse_fields=True)) as doc:
        assert form_settings(doc)["fields"] == list(reversed(FIELD_NAMES))


def test_page_lines_normalize_whitespace_in_reading_order(tmp_path):
    with pymupdf.open(build_form(tmp_path / "form.pdf")) as doc:
        lines = page_lines(doc[1])
    assert lines[:3] == ["FOR THE ORGANIZATION", "By: ______________________ Date:", "Interim Manager"]


@pytest.mark.parametrize(("find", "replace"), [("Interim Manager", "Manager"), ("Interim", "")])
def test_edit_text_redraws_the_line_from_its_original_start_and_keeps_fields(tmp_path, find, replace):
    source = build_form(tmp_path / "form.pdf")
    with pymupdf.open(source) as doc:
        before = field_contract(doc)
        edit = edit_text(doc, 2, find, replace)
        doc.save(tmp_path / "edited.pdf", garbage=3, deflate=True)
    assert (edit.old_line, edit.new_line, edit.origin) == ("Interim Manager", "Manager", (90.0, 200.0))
    assert edit.font_used == "Times-Roman"
    with pymupdf.open(tmp_path / "edited.pdf") as edited:
        page = edited[1]
        assert field_contract(edited) == before
        assert "Interim" not in page.get_text()
        assert page_lines(page)[2] == "Manager"
        (hit,) = page.search_for("Manager")
        assert hit.x0 == pytest.approx(90, abs=0.5)


@pytest.mark.parametrize(
    ("page", "find", "message"),
    [
        (2, "Missing words", "found 0"),
        (2, "a", "use a longer --find"),
        (2, "Date:", "overlaps form field 'signedDate'"),
        (3, "Manager", "outside 1-2"),
    ],
)
def test_edit_text_refuses_unsafe_edits(tmp_path, page, find, message):
    with pymupdf.open(build_form(tmp_path / "form.pdf")) as doc, pytest.raises(FormError, match=re.escape(message)):
        edit_text(doc, page, find, "x")


def test_edit_text_embeds_a_font_file_as_a_subset(tmp_path):
    fontfile = tmp_path / "serif.cff"
    fontfile.write_bytes(pymupdf.Font("tiro").buffer)
    with pymupdf.open(build_form(tmp_path / "form.pdf")) as doc:
        edit = edit_text(doc, 2, "Interim Manager", "Manager", fontfile=fontfile)
        doc.save(tmp_path / "edited.pdf", garbage=3, deflate=True)
    assert edit.font_used == "serif.cff"
    with pymupdf.open(tmp_path / "edited.pdf") as edited:
        assert any("+" in entry[3] for entry in edited[1].get_fonts(full=True))  # subset tag ABCDEF+


def test_stand_in_font_follows_family_and_style():
    assert stand_in_font("ABCDEF+TimesNewRomanPSMT", 4) == "tiro"
    assert stand_in_font("ABCDEF+TimesNewRomanPS-BoldMT", 4 | 16) == "tibo"
    assert stand_in_font("Arial-ItalicMT", 2) == "heit"
    assert stand_in_font("CourierNewPSMT", 8) == "cour"


def _save_edit(source, target):
    with pymupdf.open(source) as doc:
        edit_text(doc, 2, "Interim Manager", "Manager")
        doc.save(target, garbage=3, deflate=True)
    return target


def test_compare_reports_a_text_only_edit_without_errors(tmp_path):
    source = build_form(tmp_path / "form.pdf")
    edited = _save_edit(source, tmp_path / "edited.pdf")
    with pymupdf.open(source) as old, pymupdf.open(edited) as new:
        report = compare_forms(old, new)
    assert report["summary"]["errors"] == 0
    assert report["text_changes"] == [{"page": 2, "removed": ["Interim Manager"], "added": ["Manager"]}]
    assert report["summary"]["pixel_changed_pages"] == [2]
    assert report["summary"]["fields"] == 4


def test_compare_flags_missing_added_and_moved_fields(tmp_path):
    source = build_form(tmp_path / "form.pdf")
    with pymupdf.open(source) as doc:
        page = doc[1]
        for widget in page.widgets():
            if widget.field_name == "printName":
                page.delete_widget(widget)
                break
        for widget in page.widgets():
            if widget.field_name == "signedDate":
                widget.rect = widget.rect + (0, 12, 0, 12)
                widget.update()
        added = pymupdf.Widget()
        added.field_type = pymupdf.PDF_WIDGET_TYPE_TEXT
        added.field_name = "printname"  # a case change is a different field to name-based consumers
        added.rect = pymupdf.Rect(120, 287, 360, 302)
        page.add_widget(added)
        doc.save(tmp_path / "drift.pdf")
    with pymupdf.open(source) as old, pymupdf.open(tmp_path / "drift.pdf") as new:
        report = compare_forms(old, new)
    errors = {issue["code"] for issue in report["issues"] if issue["severity"] == "error"}
    assert {"field_missing", "field_added", "field_moved"} <= errors


def test_compare_flags_reordered_fields(tmp_path):
    with pymupdf.open(build_form(tmp_path / "a.pdf")) as old, pymupdf.open(build_form(tmp_path / "b.pdf", reverse_fields=True)) as new:
        report = compare_forms(old, new)
    assert {"field_order_changed", "form_field_order_changed"} <= {issue["code"] for issue in report["issues"]}
    assert report["text_changes"] == []


def test_fill_sets_values_and_field_level_read_only_without_changing_the_contract(tmp_path):
    source = build_form(tmp_path / "form.pdf")
    values = {"printName": "Pat Example", "signedDate": "12/07/2026", "agree": True}
    with pymupdf.open(source) as doc:
        shape = [(s.name, s.type, s.rect, s.structure) for s in field_contract(doc)]
        assert fill_form(doc, values, read_only=True) == [2]
        doc.save(tmp_path / "filled.pdf")
    with pymupdf.open(tmp_path / "filled.pdf") as filled:
        assert verify_fill(filled, values, read_only=True, flattened=False) == []
        after = field_contract(filled)
        assert [(s.name, s.type, s.rect, s.structure) for s in after] == shape
        assert {s.name: s.flags & pymupdf.PDF_FIELD_IS_READ_ONLY for s in after if s.name in values} == dict.fromkeys(values, 1)


@pytest.mark.parametrize(
    ("values", "message"),
    [
        ({"nope": "x"}, "no fields named ['nope']"),
        ({"signerSignature": "x"}, "signature field"),
        ({"agree": "yes"}, "takes true or false"),
        ({"printName": True}, "takes text"),
    ],
)
def test_fill_refuses_unknown_signature_and_mistyped_values(tmp_path, values, message):
    with pymupdf.open(build_form(tmp_path / "form.pdf")) as doc, pytest.raises(FormError, match=re.escape(message)):
        fill_form(doc, values)


def test_fill_then_flatten_leaves_values_as_page_content(tmp_path):
    from htmlpdf.forms import capture_flattened_widgets

    values = {"printName": "Pat Example"}
    with pymupdf.open(build_form(tmp_path / "form.pdf")) as doc:
        fill_form(doc, values)
        appearances = capture_flattened_widgets(doc, values)
        doc.bake(annots=False, widgets=True)
        doc.save(tmp_path / "flat.pdf")
    with pymupdf.open(tmp_path / "flat.pdf") as flat:
        assert verify_fill(flat, values, read_only=False, flattened=True, appearances=appearances) == []


def test_fill_rejects_unsupported_buttons_before_changing_any_field(tmp_path):
    with pymupdf.open(build_form(tmp_path / "form.pdf")) as doc:
        page = doc[1]
        button = pymupdf.Widget()
        button.field_name = "action"
        button.field_type = pymupdf.PDF_WIDGET_TYPE_BUTTON
        button.rect = pymupdf.Rect(400, 400, 450, 420)
        page.add_widget(button)
        with pytest.raises(FormError, match="unsupported"):
            fill_form(doc, {"printName": "Example", "action": "click"})
        assert doc.get_form_fields().field_info("printName")["value"] in (None, "")


def test_flattened_checkbox_cannot_be_silently_verified(tmp_path):
    with pymupdf.open(build_form(tmp_path / "form.pdf")) as doc:
        fill_form(doc, {"agree": True})
        doc.bake(annots=False, widgets=True)
        doc.save(tmp_path / "flat.pdf")
    with pymupdf.open(tmp_path / "flat.pdf") as flat:
        assert verify_fill(flat, {"agree": True}, read_only=False, flattened=True)


def test_edit_rejects_rotated_text(tmp_path):
    with pymupdf.open(build_form(tmp_path / "form.pdf")) as doc:
        page = doc[1]
        page.insert_text((500, 600), "Rotated text", rotate=90)
        with pytest.raises(FormError, match="rotated"):
            edit_text(doc, 2, "Rotated text", "Replacement")


def test_flatten_verification_rejects_value_only_elsewhere(tmp_path):
    from htmlpdf.forms import capture_flattened_widgets

    values = {"printName": "Pat Example"}
    with pymupdf.open(build_form(tmp_path / "form.pdf")) as doc:
        doc[0].insert_text((72, 72), "Pat Example")
        fill_form(doc, values)
        captured = capture_flattened_widgets(doc, values)
        for widget in doc[1].widgets():
            if widget.field_name == "printName":
                doc[1].delete_widget(widget)
                break
        doc.bake(annots=False, widgets=True)
        doc.save(tmp_path / "flat.pdf")
    with pymupdf.open(tmp_path / "flat.pdf") as flat:
        assert verify_fill(flat, values, read_only=False, flattened=True, appearances=captured)


def test_edit_refuses_existing_redaction(tmp_path):
    with pymupdf.open(build_form(tmp_path / "form.pdf")) as doc:
        page = doc[1]
        page.add_redact_annot((10, 10, 30, 30))
        with pytest.raises(FormError, match="redaction"):
            edit_text(doc, 2, "Interim", "")
        assert len(list(page.annots())) == 1


def test_inherited_flags_survive_read_only(tmp_path):
    from htmlpdf.forms import field_flags, field_xref

    with pymupdf.open(build_form(tmp_path / "form.pdf")) as doc:
        page = doc[1]
        widget = next(w for w in page.widgets() if w.field_name == "printName")
        field = field_xref(doc, widget)
        parent = doc.get_new_xref()
        doc.update_object(parent, f"<< /T (group) /Ff 4098 /Kids [{field} 0 R] >>")
        doc.xref_set_key(field, "Parent", f"{parent} 0 R")
        doc.xref_set_key(field, "Ff", "null")
        refs = doc.xref_get_key(doc.pdf_catalog(), "AcroForm/Fields")[1]
        doc.xref_set_key(doc.pdf_catalog(), "AcroForm/Fields", refs.replace(f"{field} 0 R", f"{parent} 0 R"))
        with pymupdf.open(stream=doc.tobytes(), filetype="pdf") as nested:
            page = nested[1]
            widget = next(w for w in page.widgets() if w.field_name == "group.printName")
            assert field_flags(nested, widget) == 4098
            fill_form(nested, {"group.printName": "Pat"}, read_only=True)
            with pymupdf.open(stream=nested.tobytes(), filetype="pdf") as saved:
                saved_page = saved[1]
                saved_widget = next(w for w in saved_page.widgets() if w.field_name == "group.printName")
                assert field_flags(saved, saved_widget) == 4099


def test_inherited_flags_reject_parent_cycles(tmp_path):
    from htmlpdf.forms import field_flags, field_xref

    with pymupdf.open(build_form(tmp_path / "form.pdf")) as doc:
        page = doc[1]
        widget = next(w for w in page.widgets() if w.field_name == "printName")
        field = field_xref(doc, widget)
        doc.xref_set_key(field, "Ff", "null")
        doc.xref_set_key(field, "Parent", f"{field} 0 R")
        with pytest.raises(FormError, match="cycle"):
            field_flags(doc, widget)


def test_flatten_verification_rejects_background_only_even_when_pixels_match():
    with pymupdf.open() as doc:
        page = doc.new_page()
        page.insert_text((40, 100), "Requested Value")
        rect = pymupdf.Rect(40, 150, 200, 175)
        pixels = page.get_pixmap(clip=rect, alpha=False).samples
        appearances = [("name", 0, tuple(rect), pixels)]
        problems = verify_fill(doc, {"name": "Requested Value"}, read_only=False,
                               flattened=True, appearances=appearances)
        assert any("not present" in problem for problem in problems)


@pytest.mark.parametrize("flags", [1, 2, 32])
def test_flatten_refuses_unpainted_widget(tmp_path, flags):
    from htmlpdf.forms import capture_flattened_widgets

    with pymupdf.open(build_form(tmp_path / "form.pdf")) as doc:
        page = doc[1]
        widget = next(w for w in page.widgets() if w.field_name == "printName")
        doc.xref_set_key(widget.xref, "F", str(flags))
        fill_form(doc, {"printName": "Hidden Value"})
        with pytest.raises(FormError, match="flatten"):
            capture_flattened_widgets(doc, {"printName": "Hidden Value"})


def test_compare_detects_field_tree_loss_and_rotation(tmp_path):
    source = build_form(tmp_path / "form.pdf")
    with pymupdf.open(source) as old, pymupdf.open(source) as new:
        new.xref_set_key(new.pdf_catalog(), "AcroForm/Fields", "[]")
        new[1].set_rotation(180)
        codes = {issue["code"] for issue in compare_forms(old, new)["issues"] if issue["severity"] == "error"}
        assert {"form_fields_changed", "page_rotation_changed"} <= codes


def test_compare_detects_shifted_crop_box(tmp_path):
    source = build_form(tmp_path / "form.pdf")
    with pymupdf.open(source) as old, pymupdf.open(source) as new:
        new[0].set_cropbox(pymupdf.Rect(75, 50, 500, 700))
        old[0].set_cropbox(pymupdf.Rect(0, 0, 425, 650))
        assert any(i["severity"] == "error" for i in compare_forms(old, new)["issues"])


@pytest.mark.parametrize("rotation", [0, 90, 180, 270])
def test_edit_refuses_link_overlapping_line_before_redaction(tmp_path, rotation):
    source = build_form(tmp_path / "form.pdf")
    with pymupdf.open(source) as doc:
        page = doc[1]
        page.insert_link({"kind": pymupdf.LINK_URI, "from": page.search_for("Interim Manager")[0], "uri": "https://example.com"})
        page.set_rotation(rotation)
        doc.save(tmp_path / "linked.pdf")
    with pymupdf.open(tmp_path / "linked.pdf") as doc:
        with pytest.raises(FormError, match="link"):
            edit_text(doc, 2, "Interim Manager", "Manager")
        assert len(doc[1].get_links()) == 1
        assert "Interim Manager" in doc[1].get_text()


def test_edit_keeps_nonintersecting_link(tmp_path):
    source = build_form(tmp_path / "form.pdf")
    with pymupdf.open(source) as doc:
        page = doc[1]
        page.insert_link({"kind": pymupdf.LINK_URI, "from": pymupdf.Rect(20, 20, 60, 40), "uri": "https://example.com"})
        doc.save(tmp_path / "linked.pdf")
    with pymupdf.open(tmp_path / "linked.pdf") as doc:
        edit_text(doc, 2, "Interim Manager", "Manager")
        doc.save(tmp_path / "edited.pdf")
    with pymupdf.open(tmp_path / "edited.pdf") as doc:
        assert [link["uri"] for link in doc[1].get_links()] == ["https://example.com"]


def test_flatten_rotated_page_preserves_value(tmp_path):
    from htmlpdf.forms import capture_flattened_widgets

    values = {"printName": "Pat Example"}
    with pymupdf.open(build_form(tmp_path / "form.pdf")) as doc:
        doc[1].set_rotation(270)
        fill_form(doc, values)
        appearances = capture_flattened_widgets(doc, values)
        doc.bake(annots=False, widgets=True)
        doc.save(tmp_path / "flat.pdf")
    with pymupdf.open(tmp_path / "flat.pdf") as doc:
        assert verify_fill(doc, values, read_only=False, flattened=True, appearances=appearances) == []


def test_flatten_rejects_off_page_checkbox(tmp_path):
    from htmlpdf.forms import capture_flattened_widgets

    with pymupdf.open(build_form(tmp_path / "form.pdf")) as doc:
        page = doc[1]
        widget = next(w for w in page.widgets() if w.field_name == "agree")
        widget.rect = pymupdf.Rect(1000, 1000, 1020, 1020)
        widget.update()
        fill_form(doc, {"agree": True})
        with pytest.raises(FormError, match="flatten"):
            capture_flattened_widgets(doc, {"agree": True})


def test_edit_refuses_replacement_extending_into_widget(tmp_path):
    with pymupdf.open(build_form(tmp_path / "form.pdf")) as doc:
        page = doc[1]
        widget = pymupdf.Widget()
        widget.field_name = "nearby"
        widget.field_type = pymupdf.PDF_WIDGET_TYPE_TEXT
        widget.rect = pymupdf.Rect(220, 185, 400, 205)
        page.add_widget(widget)
        with pytest.raises(FormError, match="overlaps"):
            edit_text(doc, 2, "Interim Manager", "A much longer replacement that reaches the field")


def test_compare_detects_a_widget_disconnected_from_the_field_tree(tmp_path):
    from htmlpdf.forms import field_xref

    source = build_form(tmp_path / "form.pdf")
    with pymupdf.open(source) as original, pymupdf.open(source) as changed:
        page = changed[1]
        widget = next(w for w in page.widgets() if w.field_name == "printName")
        changed.xref_set_key(field_xref(changed, widget), "Kids", "[]")
        result = compare_forms(original, changed)
        assert "field_tree_changed" in {issue["code"] for issue in result["issues"]}
