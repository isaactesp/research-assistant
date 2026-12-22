"""Text extraction for the supported formats, and chunking."""
import io
from pathlib import Path

import pdfplumber
from bs4 import BeautifulSoup
from docx import Document
from docx.table import Table

from app.logging_setup import get_logger

logger = get_logger("parser")

CHUNK_SIZE = 500
CHUNK_OVERLAP = 50


class ParseError(ValueError):
    """The file is unsupported, unreadable or has no text."""


def _parse_pdf(data: bytes) -> str:
    with pdfplumber.open(io.BytesIO(data)) as pdf:
        return "\n\n".join(page.extract_text() or "" for page in pdf.pages)


def _parse_docx(data: bytes) -> str:
    # iter_inner_content keeps paragraphs and tables in reading order
    lines = []
    for block in Document(io.BytesIO(data)).iter_inner_content():
        if isinstance(block, Table):
            lines += [" | ".join(cell.text.strip() for cell in row.cells) for row in block.rows]
        else:
            lines.append(block.text)
    return "\n".join(line for line in lines if line.strip())


def _parse_html(data: bytes) -> str:
    soup = BeautifulSoup(data, "html.parser")
    for tag in soup(["script", "style", "noscript", "template"]):
        tag.decompose()
    return soup.get_text(separator="\n", strip=True)


def _parse_txt(data: bytes) -> str:
    try:
        return data.decode("utf-8-sig")
    except UnicodeDecodeError:
        return data.decode("cp1252", errors="replace")


PARSERS = {
    ".pdf": ("PDF", _parse_pdf),
    ".docx": ("DOCX", _parse_docx),
    ".html": ("HTML", _parse_html),
    ".htm": ("HTML", _parse_html),
    ".txt": ("TXT", _parse_txt),
}


def extract_text(filename: str, data: bytes) -> tuple[str, str]:
    """Return (text, file_type) for an uploaded file."""
    extension = Path(filename).suffix.lower()
    if extension not in PARSERS:
        raise ParseError(
            f"Unsupported file format: '{extension}'. Supported: {', '.join(PARSERS)}"
        )
    file_type, parse = PARSERS[extension]
    try:
        text = parse(data).strip()
    except Exception as error:  # each library raises its own errors on corrupt files
        logger.warning("could not read %s: %s", filename, error)
        raise ParseError(f"Could not read this {file_type} file. Is it damaged?") from error
    if not text:
        hint = " Scanned documents need OCR first." if file_type == "PDF" else ""
        raise ParseError(f"No text found in this {file_type} file.{hint}")
    logger.info("parsed %s (%s): %d characters", filename, file_type, len(text))
    return text, file_type


def chunk_text(text: str, size: int = CHUNK_SIZE, overlap: int = CHUNK_OVERLAP) -> list[str]:
    """Split text into overlapping chunks, cutting at whitespace when possible."""
    if not 0 <= overlap < size // 2:
        raise ValueError("overlap must be smaller than half the chunk size")
    chunks = []
    start = 0
    while start < len(text):
        end = min(start + size, len(text))
        if end < len(text):
            # only look in the second half, so chunks never get too small
            for position in range(end, start + size // 2, -1):
                if text[position].isspace():
                    end = position
                    break
        chunk = text[start:end].strip()
        if chunk:
            chunks.append(chunk)
        if end == len(text):
            break
        start = end - overlap
    return chunks
