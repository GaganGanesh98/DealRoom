"""Split a document's text into chunks for retrieval, remembering where each came from.

An extractor (PDF, DOCX, ...) turns a file into Blocks: one paragraph each, with its
page when the format has pages. The chunker packs consecutive paragraphs of the same
page into chunks of at most MAX_CHARS, so every chunk can be cited as "p.3 ¶2-4".
A single paragraph longer than MAX_CHARS is cut at sentence ends.
"""

import re
from dataclasses import dataclass

MAX_CHARS = 800  # about 150-200 words: small enough to cite precisely, big enough to read
SENTENCE_END = re.compile(r"(?<=[.!?])\s+")


@dataclass(frozen=True)
class Block:
    text: str
    paragraph: int  # 1-based, counted within its page (or the whole document if no pages)
    page: int | None = None


@dataclass(frozen=True)
class Chunk:
    position: int  # 1-based reading order; "DR-012#3" is the 3rd chunk of DR-012
    text: str
    page: int | None
    paragraph_start: int
    paragraph_end: int

    def location(self) -> str:
        """Human-readable place in the document, e.g. "p.3 ¶2-4" or "¶5"."""
        paragraphs = (f"¶{self.paragraph_start}" if self.paragraph_start == self.paragraph_end
                      else f"¶{self.paragraph_start}-{self.paragraph_end}")
        return paragraphs if self.page is None else f"p.{self.page} {paragraphs}"


def paragraphs(text: str, page: int | None = None) -> list[Block]:
    """Plain text or Markdown -> one Block per paragraph (paragraphs are split by blank lines)."""
    parts = [p.strip() for p in re.split(r"\n\s*\n", text)]
    return [Block(p, number, page) for number, p in enumerate((p for p in parts if p), start=1)]


def chunk(blocks: list[Block], max_chars: int = MAX_CHARS) -> list[Chunk]:
    chunks: list[Chunk] = []
    current: list[Block] = []

    def close_current() -> None:
        if current:
            chunks.append(Chunk(
                position=len(chunks) + 1,
                text="\n\n".join(b.text for b in current),
                page=current[0].page,
                paragraph_start=current[0].paragraph,
                paragraph_end=current[-1].paragraph,
            ))
            current.clear()

    for block in blocks:
        for piece in _split_long(block.text, max_chars):
            size = sum(len(b.text) + 2 for b in current) + len(piece)
            if current and (block.page != current[0].page or size > max_chars):
                close_current()  # never mix pages in one chunk, never pass the size limit
            current.append(Block(piece, block.paragraph, block.page))
    close_current()
    return chunks


def _split_long(text: str, max_chars: int) -> list[str]:
    """Cut an over-long paragraph at sentence ends; cut a sentence that alone is too long."""
    if len(text) <= max_chars:
        return [text]
    pieces: list[str] = []
    current = ""
    for sentence in SENTENCE_END.split(text.strip()):
        while len(sentence) > max_chars:  # no sentence end to cut at: hard cut
            if current:
                pieces.append(current)
                current = ""
            pieces.append(sentence[:max_chars])
            sentence = sentence[max_chars:]
        if current and len(current) + 1 + len(sentence) > max_chars:
            pieces.append(current)
            current = ""
        current = f"{current} {sentence}" if current else sentence
    if current:
        pieces.append(current)
    return pieces
