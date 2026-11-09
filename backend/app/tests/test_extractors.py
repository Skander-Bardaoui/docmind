from pathlib import Path

import pytest

from app.services.ingestion.extractors import (
    EmptyDocumentError,
    UnreadableDocumentError,
    UnsupportedFileTypeError,
    extract,
)

FIXTURES = Path(__file__).parent / "fixtures"


def test_extract_txt_as_single_page():
    pages = extract(FIXTURES / "sample.txt")

    assert len(pages) == 1
    assert pages[0].page_number == 1
    assert "DocMind" in pages[0].text


def test_extract_markdown_as_single_page():
    pages = extract(FIXTURES / "sample.md")

    assert len(pages) == 1
    assert pages[0].page_number == 1
    assert "# DocMind" in pages[0].text


def test_extract_pdf_keeps_page_numbers():
    pages = extract(FIXTURES / "sample.pdf")

    assert [page.page_number for page in pages] == [1, 2]
    assert "Premiere page" in pages[0].text
    assert "Deuxieme page" in pages[1].text


def test_extract_docx_as_single_page():
    pages = extract(FIXTURES / "sample.docx")

    assert len(pages) == 1
    assert pages[0].page_number == 1
    assert "DocMind" in pages[0].text
    assert "Deuxieme paragraphe" in pages[0].text


def test_extract_pptx_keeps_slide_numbers(tmp_path):
    from pptx import Presentation

    presentation = Presentation()
    first = presentation.slides.add_slide(presentation.slide_layouts[1])
    first.shapes.title.text = "Plan DocMind"
    first.placeholders[1].text = "Premiere diapositive"

    second = presentation.slides.add_slide(presentation.slide_layouts[1])
    second.shapes.title.text = "Budget 2026"
    second.placeholders[1].text = "Deuxieme diapositive"
    table = second.shapes.add_table(2, 2, 0, 0, 4000000, 1000000).table
    table.cell(1, 1).text = "Montant previsionnel"

    path = tmp_path / "sample.pptx"
    presentation.save(path)

    pages = extract(path)

    assert [page.page_number for page in pages] == [1, 2]
    assert "Plan DocMind" in pages[0].text
    assert "Premiere diapositive" in pages[0].text
    assert "Budget 2026" in pages[1].text
    assert "Montant previsionnel" in pages[1].text


def test_empty_pptx_raises(tmp_path):
    from pptx import Presentation

    presentation = Presentation()
    path = tmp_path / "empty.pptx"
    presentation.save(path)

    with pytest.raises(EmptyDocumentError, match="contains no text"):
        extract(path)


def test_scanned_pdf_raises_clear_error():
    with pytest.raises(EmptyDocumentError, match="scanned"):
        extract(FIXTURES / "scanned.pdf")


def test_empty_file_raises(tmp_path):
    empty = tmp_path / "empty.txt"
    empty.write_text("", encoding="utf-8")

    with pytest.raises(EmptyDocumentError, match="empty"):
        extract(empty)


def test_unsupported_extension_raises():
    with pytest.raises(UnsupportedFileTypeError, match="Unsupported file type"):
        extract("rapport.xlsx")


def test_corrupted_pdf_raises_unreadable(tmp_path):
    broken = tmp_path / "broken.pdf"
    broken.write_bytes(b"this is not a pdf")

    with pytest.raises(UnreadableDocumentError, match="Cannot read PDF"):
        extract(broken)


def test_missing_file_raises_unreadable(tmp_path):
    with pytest.raises(UnreadableDocumentError, match="Cannot access"):
        extract(tmp_path / "missing.txt")
