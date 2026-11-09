from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path


class DocumentExtractionError(Exception):
    """Base error for unreadable or empty documents."""


class UnsupportedFileTypeError(DocumentExtractionError):
    """Raised when the file extension is not supported."""


class EmptyDocumentError(DocumentExtractionError):
    """Raised when a document contains no usable text."""


class UnreadableDocumentError(DocumentExtractionError):
    """Raised when a document cannot be parsed."""


@dataclass(frozen=True)
class PageText:
    page_number: int
    text: str


_SUPPORTED_SUFFIXES = {".pdf", ".docx", ".pptx", ".txt", ".md"}


def extract(path: str | Path) -> list[PageText]:
    """Extract text pages from a supported document, keeping page numbers."""
    file_path = Path(path)
    suffix = file_path.suffix.lower()
    if suffix not in _SUPPORTED_SUFFIXES:
        supported = ", ".join(sorted(_SUPPORTED_SUFFIXES))
        raise UnsupportedFileTypeError(
            f"Unsupported file type '{suffix}'. Supported types: {supported}."
        )

    try:
        size = file_path.stat().st_size
    except OSError as exc:
        raise UnreadableDocumentError(f"Cannot access {file_path.name}: {exc}") from exc
    if size == 0:
        raise EmptyDocumentError(f"{file_path.name} is empty.")

    if suffix == ".pdf":
        return _extract_pdf(file_path)
    if suffix == ".docx":
        return _extract_docx(file_path)
    if suffix == ".pptx":
        return _extract_pptx(file_path)
    return _extract_plain_text(file_path)


def _extract_pdf(path: Path) -> list[PageText]:
    try:
        import pymupdf

        with pymupdf.open(path) as pdf:
            pages = [
                PageText(page_number=index + 1, text=page.get_text("text"))
                for index, page in enumerate(pdf)
            ]
    except Exception as exc:
        raise UnreadableDocumentError(f"Cannot read PDF {path.name}: {exc}") from exc

    if not any(page.text.strip() for page in pages):
        raise EmptyDocumentError(
            f"PDF {path.name} contains no extractable text; it may be a scanned "
            "document (OCR is not supported)."
        )
    return pages


def _extract_docx(path: Path) -> list[PageText]:
    try:
        from docx import Document as DocxDocument

        document = DocxDocument(str(path))
        text = "\n".join(paragraph.text for paragraph in document.paragraphs)
    except Exception as exc:
        raise UnreadableDocumentError(f"Cannot read DOCX {path.name}: {exc}") from exc

    if not text.strip():
        raise EmptyDocumentError(f"DOCX {path.name} contains no text.")
    return [PageText(page_number=1, text=text)]


def _extract_pptx(path: Path) -> list[PageText]:
    try:
        from pptx import Presentation

        presentation = Presentation(str(path))
        pages: list[PageText] = []
        for index, slide in enumerate(presentation.slides, start=1):
            parts: list[str] = []
            for shape in slide.shapes:
                parts.extend(_pptx_shape_text(shape))
            text = "\n".join(part for part in parts if part.strip())
            if text.strip():
                pages.append(PageText(page_number=index, text=text))
    except Exception as exc:
        raise UnreadableDocumentError(
            f"Cannot read PPTX {path.name}: {exc}"
        ) from exc

    if not pages:
        raise EmptyDocumentError(f"PPTX {path.name} contains no text.")
    return pages


def _pptx_shape_text(shape: object) -> list[str]:
    parts: list[str] = []
    text_frame = getattr(shape, "text_frame", None)
    if text_frame is not None:
        parts.extend(
            paragraph.text
            for paragraph in text_frame.paragraphs
            if paragraph.text.strip()
        )

    table = getattr(shape, "table", None)
    if table is not None:
        for row in table.rows:
            for cell in row.cells:
                if cell.text.strip():
                    parts.append(cell.text)

    child_shapes = getattr(shape, "shapes", None)
    if child_shapes is not None:
        for child in child_shapes:
            parts.extend(_pptx_shape_text(child))
    return parts


def _extract_plain_text(path: Path) -> list[PageText]:
    try:
        text = path.read_text(encoding="utf-8")
    except UnicodeDecodeError as exc:
        raise UnreadableDocumentError(
            f"{path.name} is not valid UTF-8 text."
        ) from exc
    except OSError as exc:
        raise UnreadableDocumentError(f"Cannot read {path.name}: {exc}") from exc

    if not text.strip():
        raise EmptyDocumentError(f"{path.name} contains no text.")
    return [PageText(page_number=1, text=text)]
