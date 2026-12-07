"""Turn an uploaded file into paragraphs (Blocks) that the chunker can cut into chunks.

One function per format. Each keeps what a citation needs: the page for PDFs, the sheet
for spreadsheets (stored as the page number), and the paragraph or row number.
Scanned PDFs (images only) have no text layer; there is no OCR, so they are rejected.
"""

import re
from io import BytesIO
from pathlib import Path

from ingest.chunking import Block, paragraphs

SUPPORTED = (".pdf", ".docx", ".xlsx", ".md", ".txt")


class ExtractionError(ValueError):
    """The file cannot be turned into text. The message is safe to show the uploader."""


def extract(filename: str, data: bytes) -> list[Block]:
    suffix = Path(filename).suffix.lower()
    readers = {".pdf": _pdf, ".docx": _docx, ".xlsx": _xlsx, ".md": _text, ".txt": _text}
    if suffix not in readers:
        raise ExtractionError(f"unsupported file type '{suffix}'; use {', '.join(SUPPORTED)}")
    try:
        blocks = readers[suffix](data)
    except ExtractionError:
        raise
    except Exception as error:  # a corrupt file must fail this upload, not the server
        raise ExtractionError(f"could not read {suffix} file: {type(error).__name__}") from error
    if not blocks:
        raise ExtractionError("no text found (a scanned PDF needs OCR, which is not supported)")
    return blocks


def _text(data: bytes) -> list[Block]:
    return paragraphs(data.decode("utf-8-sig", errors="replace"))


def _pdf(data: bytes) -> list[Block]:
    from pypdf import PdfReader

    reader = PdfReader(BytesIO(data))
    if reader.is_encrypted:
        raise ExtractionError("password-protected PDFs are not supported")
    blocks: list[Block] = []
    for number, page in enumerate(reader.pages, start=1):
        blocks += paragraphs(_pdf_paragraph_breaks(page.extract_text() or ""), page=number)
    return blocks


def _pdf_paragraph_breaks(text: str) -> str:
    """PDF text comes as visual lines, often without blank lines between paragraphs.
    Heuristic: a line that ends a sentence (. ! ? :) ends a paragraph. Over-splitting is
    harmless because the chunker packs short paragraphs back together."""
    return re.sub(r"([.!?:])[ \t]*\n(?=\S)", r"\1\n\n", text)


def _docx(data: bytes) -> list[Block]:
    from docx import Document
    from docx.table import Table

    texts: list[str] = []
    # Paragraphs and tables in document order; a table row becomes "cell | cell | cell".
    for item in Document(BytesIO(data)).iter_inner_content():
        if isinstance(item, Table):
            texts += [" | ".join(c.text.strip() for c in row.cells) for row in item.rows]
        else:
            texts.append(item.text)
    kept = [t.strip() for t in texts if t.strip()]
    return [Block(text, number) for number, text in enumerate(kept, start=1)]


def _xlsx(data: bytes) -> list[Block]:
    from openpyxl import load_workbook

    # read_only streams rows; data_only gives the value Excel last computed, not the
    # formula. A file written by a script and never opened in Excel has no computed
    # values, so its formula cells come out empty.
    workbook = load_workbook(BytesIO(data), read_only=True, data_only=True)
    blocks: list[Block] = []
    for sheet_number, sheet in enumerate(workbook.worksheets, start=1):
        for row_number, row in enumerate(sheet.iter_rows(values_only=True), start=1):
            cells = [str(v) for v in row if v is not None and str(v).strip()]
            if cells:
                # The sheet name on every row, so a chunk taken from the middle of a sheet
                # still says where it came from. The row number is the paragraph number.
                blocks.append(Block(f"[{sheet.title}] " + " | ".join(cells), row_number,
                                    page=sheet_number))
    workbook.close()
    return blocks
