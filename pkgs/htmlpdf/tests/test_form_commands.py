import json
import os
import subprocess
import sys
from pathlib import Path

import pymupdf
import pytest

from form_samples import build_form
from htmlpdf import cli

PACKAGE_ROOT = Path(cli.__file__).resolve().parents[1]
EDIT = ("--page", "2", "--find", "Interim Manager", "--replace", "Manager")


def htmlpdf(*args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, "-m", "htmlpdf", *args],
        capture_output=True,
        text=True,
        check=False,
        env={**os.environ, "PYTHONPATH": str(PACKAGE_ROOT)},
    )


def test_form_is_a_top_level_command():
    result = htmlpdf("form", "--help")
    assert result.returncode == 0, result.stderr
    for name in ("fields", "edit-text", "compare", "fill"):
        assert name in result.stdout


def test_fields_prints_and_writes_the_contract(tmp_path):
    form = build_form(tmp_path / "form.pdf")
    result = htmlpdf("form", "fields", str(form), "--json", str(tmp_path / "fields.json"))
    assert result.returncode == 0, result.stderr
    assert "'signerSignature'" in result.stdout
    data = json.loads((tmp_path / "fields.json").read_text())
    assert [field["name"] for field in data["fields"]] == ["signedDate", "printName", "agree", "signerSignature"]


def test_edit_text_dry_run_writes_nothing(tmp_path):
    form = build_form(tmp_path / "form.pdf")
    result = htmlpdf("form", "edit-text", str(form), *EDIT, "--dry-run")
    assert result.returncode == 0, result.stderr
    assert "'Interim Manager' → 'Manager'" in result.stdout
    assert "Times-Roman" in result.stdout
    assert sorted(path.name for path in tmp_path.iterdir()) == ["form.pdf"]


def test_edit_text_then_strict_compare_passes_and_previews_the_page(tmp_path):
    form = build_form(tmp_path / "form.pdf")
    edited = tmp_path / "edited.pdf"
    result = htmlpdf("form", "edit-text", str(form), "-o", str(edited), *EDIT,
                     "--report-json", str(tmp_path / "edit.json"), "--dpi", "50")
    assert result.returncode == 0, result.stderr + result.stdout
    assert (tmp_path / "edited-preview" / "page-02.png").is_file()
    report = json.loads((tmp_path / "edit.json").read_text())
    assert report["edit"]["new_line"] == "Manager"
    assert report["summary"]["errors"] == 0
    strict = htmlpdf("form", "compare", str(form), str(edited), "--strict", "--preview", "none")
    assert strict.returncode == 0, strict.stdout
    assert "p2 - Interim Manager" in strict.stdout
    assert "p2 + Manager" in strict.stdout


def test_compare_strict_exits_2_on_field_drift(tmp_path):
    old = build_form(tmp_path / "a.pdf")
    new = build_form(tmp_path / "b.pdf", reverse_fields=True)
    result = htmlpdf("form", "compare", str(old), str(new), "--strict", "--preview", "none")
    assert result.returncode == 2
    assert "ERROR field_order_changed" in result.stdout


def test_fill_writes_read_only_values_and_refuses_unknown_fields(tmp_path):
    form = build_form(tmp_path / "form.pdf")
    (tmp_path / "values.json").write_text(json.dumps({"printName": "Pat Example", "agree": True}))
    result = htmlpdf("form", "fill", str(form), str(tmp_path / "values.json"), "-o", str(tmp_path / "filled.pdf"),
                     "--read-only", "--preview", "none")
    assert result.returncode == 0, result.stderr + result.stdout
    with pymupdf.open(tmp_path / "filled.pdf") as filled:
        assert filled.get_form_fields().field_info("printName")["value"] == "Pat Example"
    (tmp_path / "bad.json").write_text(json.dumps({"nope": "x"}))
    refused = htmlpdf("form", "fill", str(form), str(tmp_path / "bad.json"), "-o", str(tmp_path / "bad.pdf"))
    assert refused.returncode == 1
    assert "htmlpdf: no fields named ['nope']" in refused.stderr
    assert not (tmp_path / "bad.pdf").exists()


def test_output_must_differ_from_input(tmp_path):
    form = build_form(tmp_path / "form.pdf")
    result = htmlpdf("form", "edit-text", str(form), "-o", str(form), *EDIT)
    assert result.returncode == 1
    assert "output must differ from the input" in result.stderr


def test_reports_cannot_replace_inputs_or_output(tmp_path):
    form = build_form(tmp_path / "form.pdf")
    original = form.read_bytes()
    output = tmp_path / "edited.pdf"
    output.write_bytes(b"existing")
    for report in (form, output):
        result = htmlpdf("form", "edit-text", str(form), "-o", str(output), *EDIT,
                         "--report-json", str(report), "--preview", "none")
        assert result.returncode != 0
        assert form.read_bytes() == original
        assert output.read_bytes() == b"existing"
    result = htmlpdf("form", "fields", str(form), "--json", str(form))
    assert result.returncode != 0
    assert form.read_bytes() == original


@pytest.mark.parametrize("report_name", ["out.pdf/report.json", ".out-preview.lock"])
def test_report_collision_has_no_side_effects(tmp_path, report_name):
    form = build_form(tmp_path / "form.pdf")
    output = tmp_path / "new" / "out.pdf"
    report = tmp_path / "new" / report_name
    result = htmlpdf("form", "edit-text", str(form), "-o", str(output), *EDIT, "--report-json", str(report))
    assert result.returncode != 0
    assert not (tmp_path / "new").exists()


@pytest.mark.skipif(sys.platform != "darwin" or os.pathconf("/private/tmp", 11) != 0, reason="requires case-insensitive volume")
@pytest.mark.parametrize("report_name", ["OUT.PDF/report.json", ".OUT-preview.lock", "OUT.PDF"])
def test_case_alias_report_collision_has_no_side_effects(tmp_path, report_name):
    form = build_form(tmp_path / "form.pdf")
    output = tmp_path / "new" / "out.pdf"
    result = htmlpdf("form", "edit-text", str(form), "-o", str(output), *EDIT,
                     "--report-json", str(tmp_path / "new" / report_name))
    assert result.returncode != 0
    assert not (tmp_path / "new").exists()


def test_path_validation_respects_case_sensitive_volume(tmp_path, monkeypatch):
    from htmlpdf import form_commands

    monkeypatch.setattr(form_commands.sys, "platform", "darwin")
    monkeypatch.setattr(form_commands.os, "pathconf", lambda *_: 1)
    output = tmp_path / "out.pdf"
    assert form_commands._report_path(str(tmp_path / "OUT.PDF"), output) == tmp_path / "OUT.PDF"


def test_path_validation_rejects_unicode_canonical_alias(tmp_path, monkeypatch):
    from htmlpdf import form_commands
    from htmlpdf.forms import FormError

    monkeypatch.setattr(form_commands.sys, "platform", "darwin")
    monkeypatch.setattr(form_commands.os, "pathconf", lambda *_: 0)
    with pytest.raises(FormError):
        form_commands._report_path(str(tmp_path / "cafe\u0301.pdf" / "report.json"), tmp_path / "café.pdf")


def test_fill_rejects_values_output_collision(tmp_path):
    form = build_form(tmp_path / "form.pdf")
    values = tmp_path / "values.json"
    values.write_text('{"printName": "Pat"}')
    result = htmlpdf("form", "fill", str(form), str(values), "-o", str(values), "--preview", "none")
    assert result.returncode != 0
    assert json.loads(values.read_text()) == {"printName": "Pat"}


def test_failed_verification_preserves_existing_destination(tmp_path):
    form = build_form(tmp_path / "form.pdf")
    output = tmp_path / "output.pdf"
    values = tmp_path / "values.json"
    values.write_text('{"printName": "Pat"}')
    for mode in ("edit-text", "fill"):
        output.write_bytes(b"existing")
        script = ("import sys; from htmlpdf import cli, form_commands as fc; "
                  + ("original=fc.compare_forms; fc.compare_forms=lambda *a: dict(original(*a), summary=dict(original(*a)[\"summary\"], errors=1)); " if mode == "edit-text" else "fc.verify_fill=lambda *a, **k: [\"failed\"]; ")
                  + "sys.argv = " + repr(["htmlpdf", "form", mode, str(form)] +
                    (["-o", str(output), *EDIT] if mode == "edit-text" else [str(values), "-o", str(output)]) + ["--preview", "none"]) + "; cli.main()")
        result = subprocess.run([sys.executable, "-c", script], capture_output=True, text=True,
                                env={**os.environ, "PYTHONPATH": str(PACKAGE_ROOT)}, check=False)
        assert result.returncode == 2, result.stderr
        assert output.read_bytes() == b"existing"
        assert not list(tmp_path.glob(".output.htmlpdf-*"))
        output.unlink()
        result = subprocess.run([sys.executable, "-c", script], capture_output=True, text=True,
                                env={**os.environ, "PYTHONPATH": str(PACKAGE_ROOT)}, check=False)
        assert result.returncode == 2, result.stderr
        assert not output.exists()
        assert not list(tmp_path.glob(".output.htmlpdf-*"))


def test_preview_conflicts_preserve_destination_and_unowned_files(tmp_path):
    form = build_form(tmp_path / "form.pdf")
    values = tmp_path / "values.json"
    values.write_text('{"printName": "Pat"}')
    output = tmp_path / "output.pdf"
    preview = tmp_path / "output-preview"
    preview.mkdir()
    (preview / "keep.txt").write_text("keep")
    for arguments in (("edit-text", str(form), "-o", str(output), *EDIT),
                      ("fill", str(form), str(values), "-o", str(output))):
        output.write_bytes(b"existing")
        result = htmlpdf("form", *arguments)
        assert result.returncode != 0
        assert output.read_bytes() == b"existing"
        assert (preview / "keep.txt").read_text() == "keep"
    copied = preview / "original.pdf"
    copied.write_bytes(form.read_bytes())
    output.write_bytes(form.read_bytes())
    result = htmlpdf("form", "compare", str(copied), str(output), "--preview", "all")
    assert result.returncode != 0
    assert copied.exists() and (preview / "keep.txt").exists()


def test_flatten_checkbox_both_states(tmp_path):
    form = build_form(tmp_path / "form.pdf")
    values = tmp_path / "values.json"
    for checked in (True, False):
        values.write_text(json.dumps({"printName": "Pat Example", "agree": checked}))
        output = tmp_path / f"flat-{checked}.pdf"
        result = htmlpdf("form", "fill", str(form), str(values), "-o", str(output), "--flatten", "--preview", "none")
        assert result.returncode == 0, result.stderr + result.stdout
        with pymupdf.open(output) as doc:
            assert not any(list(page.widgets()) for page in doc)


def test_owned_previews_can_be_replaced_but_unowned_symlinks_cannot(tmp_path):
    form = build_form(tmp_path / "form.pdf")
    output = tmp_path / "output.pdf"
    args = ("form", "edit-text", str(form), "-o", str(output), *EDIT)
    assert htmlpdf(*args).returncode == 0
    assert htmlpdf(*args).returncode == 0
    preview = tmp_path / "output-preview"
    preview.unlink()
    unrelated = tmp_path / "unrelated"
    unrelated.mkdir()
    (unrelated / "keep").write_text("keep")
    preview.symlink_to(unrelated, target_is_directory=True)
    before = output.read_bytes()
    assert htmlpdf(*args).returncode != 0
    assert output.read_bytes() == before
    assert (unrelated / "keep").read_text() == "keep"


def test_publication_failures_preserve_destination(tmp_path):
    form = build_form(tmp_path / "form.pdf")
    output = tmp_path / "output.pdf"
    for failure in ("preview", "report"):
        for existing in (False, True):
            if existing:
                output.write_bytes(b"prior PDF")
            else:
                output.unlink(missing_ok=True)
            args = ["htmlpdf", "form", "edit-text", str(form), "-o", str(output), *EDIT,
                    "--report-json", str(tmp_path / "report.json")]
            target = "save_previews_atomically" if failure == "preview" else "write_json"
            script = ("import sys; from htmlpdf import cli, form_commands as fc; "
                      "def_fail=lambda *a, **k: (_ for _ in ()).throw(OSError('induced failure')); "
                      f"fc.{target}=def_fail; sys.argv={args!r}; cli.main()")
            result = subprocess.run([sys.executable, "-c", script], capture_output=True, text=True,
                                    env={**os.environ, "PYTHONPATH": str(PACKAGE_ROOT)}, check=False)
            assert result.returncode != 0
            assert output.read_bytes() == b"prior PDF" if existing else not output.exists()


def test_refresh_legacy_preview_preserves_its_unmarked_target(tmp_path):
    form = build_form(tmp_path / "form.pdf")
    output = tmp_path / "output.pdf"
    args = ("form", "edit-text", str(form), "-o", str(output), *EDIT)
    assert htmlpdf(*args).returncode == 0
    preview = tmp_path / "output-preview"
    legacy = preview.resolve()
    (legacy / ".htmlpdf-preview.json").unlink()
    original = (legacy / "page-02.png").read_bytes()
    result = htmlpdf(*args)
    assert result.returncode == 0, result.stderr
    assert preview.resolve() != legacy
    assert (legacy / "page-02.png").read_bytes() == original


def test_invalid_selection_and_disguised_symlink_preserve_output(tmp_path):
    form = build_form(tmp_path / "form.pdf")
    output = tmp_path / "output.pdf"
    output.write_bytes(b"prior PDF")
    args = ("form", "edit-text", str(form), "-o", str(output), *EDIT)
    assert htmlpdf(*args, "--preview", "invalid").returncode != 0
    assert output.read_bytes() == b"prior PDF"
    target = tmp_path / ".output-preview-not-a-legacy-name"
    target.mkdir()
    (target / "page-02.png").write_bytes(b"keep")
    (tmp_path / "output-preview").symlink_to(target.name)
    assert htmlpdf(*args).returncode != 0
    assert output.read_bytes() == b"prior PDF"
    assert (target / "page-02.png").read_bytes() == b"keep"

def test_late_pdf_failure_restores_report_and_preview(tmp_path, monkeypatch):
    from htmlpdf import cli, form_commands

    source = build_form(tmp_path / "source.pdf")
    output, report = tmp_path / "out.pdf", tmp_path / "report.json"
    preview = tmp_path / "out-preview"
    args = ["htmlpdf", "form", "edit-text", str(source), "-o", str(output), *EDIT, "--report-json", str(report)]
    replace = os.replace

    def reject_pdf(src, dst):
        if Path(dst) == output:
            raise OSError("cannot publish PDF")
        return replace(src, dst)

    for existing in (False, True):
        if existing:
            assert htmlpdf(*args[1:]).returncode == 0
            report.write_text("previous report")
        snapshot = (output.read_bytes(), os.readlink(preview)) if existing else None
        with monkeypatch.context() as patch:
            patch.setattr(sys, "argv", args)
            patch.setattr(form_commands.os, "replace", reject_pdf)
            with pytest.raises((OSError, SystemExit)):
                cli.main()
        if snapshot:
            assert output.read_bytes() == snapshot[0]
            assert report.read_text() == "previous report"
            assert os.readlink(preview) == snapshot[1]
            assert (preview / "page-02.png").is_file()
        else:
            assert not any(item.exists() or item.is_symlink() for item in (output, report, preview))
