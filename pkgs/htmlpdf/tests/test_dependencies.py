import pymupdf


def version_tuple(text: str) -> tuple[int, ...]:
    return tuple(int(part) for part in text.split(".") if part.isdigit())


def test_pymupdf_is_the_2_2_line_or_newer() -> None:
    # Form commands rely on the 2.x unified field model (Document.get_form_fields).
    assert version_tuple(pymupdf.VersionBind) >= (2, 2)
    assert hasattr(pymupdf.Document, "get_form_fields")
