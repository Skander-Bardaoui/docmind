from app.services.ingestion.cleaning import clean_pages, clean_text
from app.services.ingestion.extractors import PageText


def test_clean_text_normalizes_whitespace_and_hyphenation():
    raw = "Docu-\nment   utile.\r\n\r\n\r\nSuite\tdu texte.  "

    assert clean_text(raw) == "Document utile.\n\nSuite du texte."


def test_clean_pages_removes_repeated_headers_and_footers():
    pages = [
        PageText(1, "Rapport DocMind\nContenu de la page un.\nConfidentiel"),
        PageText(2, "Rapport DocMind\nContenu de la page deux.\nConfidentiel"),
        PageText(3, "Rapport DocMind\nContenu de la page trois.\nConfidentiel"),
    ]

    cleaned = clean_pages(pages)

    assert [page.text for page in cleaned] == [
        "Contenu de la page un.",
        "Contenu de la page deux.",
        "Contenu de la page trois.",
    ]
    assert [page.page_number for page in cleaned] == [1, 2, 3]


def test_clean_pages_keeps_unique_edge_lines():
    pages = [
        PageText(1, "Titre A\nContenu un.\nPied A"),
        PageText(2, "Titre B\nContenu deux.\nPied B"),
        PageText(3, "Titre C\nContenu trois.\nPied C"),
    ]

    cleaned = clean_pages(pages)

    assert cleaned[0].text == "Titre A\nContenu un.\nPied A"


def test_clean_pages_drops_pages_that_become_empty():
    pages = [PageText(1, "   "), PageText(2, "Texte utile.")]

    cleaned = clean_pages(pages)

    assert [page.page_number for page in cleaned] == [2]
