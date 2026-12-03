from pathlib import Path

import pymupdf

from form_samples import build_form
from htmlpdf.forms import field_contract, page_lines


def test_packaged_form_matches_the_sample_builder(tmp_path):
    fixture = Path(__file__).parent / "fixtures" / "sample-form.pdf"
    with pymupdf.open(fixture) as packaged, pymupdf.open(build_form(tmp_path / "generated.pdf")) as generated:
        assert field_contract(packaged) == field_contract(generated)
        assert [page_lines(page) for page in packaged] == [page_lines(page) for page in generated]
