import io

import pytest
from docx import Document

from app.services.parser import ParseError, chunk_text, extract_text


def make_pdf(pages: list[str]) -> bytes:
    """Build a minimal text pdf by hand, one line per page."""
    kids = " ".join(f"{4 + 2 * i} 0 R" for i in range(len(pages)))
    objects = [
        "<< /Type /Catalog /Pages 2 0 R >>",
        f"<< /Type /Pages /Kids [{kids}] /Count {len(pages)} >>",
        "<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
    ]
    for i, text in enumerate(pages):
        stream = f"BT /F1 12 Tf 72 720 Td ({text}) Tj ET"
        objects.append(
            "<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] "
            f"/Resources << /Font << /F1 3 0 R >> >> /Contents {5 + 2 * i} 0 R >>"
        )
        objects.append(f"<< /Length {len(stream)} >>\nstream\n{stream}\nendstream")
    body, offsets = "%PDF-1.4\n", []
    for number, content in enumerate(objects, 1):
        offsets.append(len(body))
        body += f"{number} 0 obj\n{content}\nendobj\n"
    xref = len(body)
    body += f"xref\n0 {len(objects) + 1}\n0000000000 65535 f \n"
    body += "".join(f"{offset:010} 00000 n \n" for offset in offsets)
    body += f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF"
    return body.encode("latin-1")


def test_pdf_keeps_pages_separated():
    text, file_type = extract_text("paper.PDF", make_pdf(["first page", "second page"]))
    assert file_type == "PDF"
    assert text == "first page\n\nsecond page"


def test_docx_keeps_tables_in_order():
    document = Document()
    document.add_paragraph("before")
    table = document.add_table(rows=1, cols=2)
    table.cell(0, 0).text, table.cell(0, 1).text = "a", "b"
    document.add_paragraph("after")
    buffer = io.BytesIO()
    document.save(buffer)
    assert extract_text("x.docx", buffer.getvalue()) == ("before\na | b\nafter", "DOCX")


def test_html_drops_scripts():
    text, _ = extract_text("x.html", b"<p>hello</p><script>alert(1)</script><style>p{}</style>")
    assert text == "hello"


def test_txt_falls_back_to_cp1252():
    assert extract_text("x.txt", "año".encode("cp1252"))[0] == "año"
    assert extract_text("x.txt", "año".encode("utf-8"))[0] == "año"


@pytest.mark.parametrize(
    "name, data", [("x.exe", b"abc"), ("noextension", b"abc"), ("x.txt", b"  \n"), ("x.pdf", b"no")]
)
def test_bad_files_raise_parse_error(name, data):
    with pytest.raises(ParseError):
        extract_text(name, data)


def test_chunks_overlap_and_cover_everything():
    words = [f"word{i}" for i in range(500)]
    chunks = chunk_text(" ".join(words))
    assert all(len(chunk) <= 500 for chunk in chunks)
    joined = " ".join(chunks)
    assert all(word in joined for word in words)
    assert chunks[0][-20:] in chunks[1]


def test_chunking_text_without_spaces_and_short_text():
    assert [len(c) for c in chunk_text("x" * 1000)] == [500, 500, 100]
    assert chunk_text("short") == ["short"]
    assert chunk_text("") == []
