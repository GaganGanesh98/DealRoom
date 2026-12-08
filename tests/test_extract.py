"""Each supported format becomes paragraphs with the right page/paragraph numbers.
Test files are built in memory, so no binary fixtures live in the repo."""

from io import BytesIO

import pytest

from ingest.chunking import chunk
from ingest.extract import ExtractionError, extract


def make_pdf(pages: list[list[str]]) -> bytes:
    from reportlab.pdfgen import canvas

    buffer = BytesIO()
    pdf = canvas.Canvas(buffer)
    for lines in pages:
        y = 800
        for line in lines:
            pdf.drawString(72, y, line)
            y -= 16
        pdf.showPage()
    pdf.save()
    return buffer.getvalue()


def test_pdf_keeps_page_numbers():
    data = make_pdf([["Revenue rose in FY2025.", "Margins held."],
                     ["The covenant was met."]])
    blocks = extract("report.pdf", data)
    assert [(b.page, b.paragraph) for b in blocks] == [(1, 1), (1, 2), (2, 1)]
    assert [c.location() for c in chunk(blocks)] == ["p.1 ¶1-2", "p.2 ¶1"]


def test_pdf_lines_of_one_sentence_stay_one_paragraph():
    blocks = extract("x.pdf", make_pdf([["The fleet has 212 trucks", "with an average age of 4.1."]]))
    assert len(blocks) == 1


def test_pdf_without_text_is_rejected():
    with pytest.raises(ExtractionError, match="no text found"):
        extract("scan.pdf", make_pdf([[]]))


def test_docx_paragraphs_and_tables_in_order():
    from docx import Document

    doc = Document()
    doc.add_paragraph("Lease terms")
    table = doc.add_table(rows=2, cols=2)
    table.cell(0, 0).text, table.cell(0, 1).text = "Site", "Rent"
    table.cell(1, 0).text, table.cell(1, 1).text = "Hamburg", "EUR 1.2m"
    doc.add_paragraph("")  # empty paragraphs are skipped
    doc.add_paragraph("Ends 2031.")
    buffer = BytesIO()
    doc.save(buffer)
    blocks = extract("leases.docx", buffer.getvalue())
    assert [b.text for b in blocks] == ["Lease terms", "Site | Rent", "Hamburg | EUR 1.2m",
                                        "Ends 2031."]
    assert [b.paragraph for b in blocks] == [1, 2, 3, 4]


def test_xlsx_sheet_is_the_page_and_row_is_the_paragraph():
    from openpyxl import Workbook

    workbook = Workbook()
    workbook.active.title = "P&L"
    workbook.active.append(["Revenue", 184.6])
    workbook.active.append([])  # empty row skipped, numbering kept
    workbook.active.append(["EBITDA", 17.9, "=B1-B3"])  # formula never computed: no value
    workbook.create_sheet("Debt").append(["Net debt", 41.2])
    buffer = BytesIO()
    workbook.save(buffer)
    blocks = extract("figures.xlsx", buffer.getvalue())
    assert [(b.page, b.paragraph, b.text) for b in blocks] == [
        (1, 1, "[P&L] Revenue | 184.6"), (1, 3, "[P&L] EBITDA | 17.9"),
        (2, 1, "[Debt] Net debt | 41.2")]


def test_markdown_and_text():
    assert [b.text for b in extract("a.md", b"# Title\n\nBody.")] == ["# Title", "Body."]
    assert extract("a.TXT", "Grüße".encode())[0].text == "Grüße"


@pytest.mark.parametrize("name, data, message", [
    ("photo.png", b"\x89PNG", "unsupported file type '.png'"),
    ("broken.pdf", b"not a pdf", "could not read .pdf file"),
    ("broken.docx", b"not a zip", "could not read .docx file"),
    ("empty.txt", b"   \n\n ", "no text found"),
])
def test_bad_files_fail_with_a_message_for_the_uploader(name, data, message):
    with pytest.raises(ExtractionError, match=message):
        extract(name, data)
