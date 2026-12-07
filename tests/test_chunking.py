"""Chunking keeps paragraphs together, never mixes pages, and respects the size limit."""

from ingest.chunking import Block, Chunk, chunk, paragraphs


def test_paragraphs_are_split_on_blank_lines_and_numbered():
    blocks = paragraphs("# Title\n\nFirst paragraph.\n\n\n  \nSecond\nstill second.")
    assert [b.paragraph for b in blocks] == [1, 2, 3]
    assert blocks[2].text == "Second\nstill second."


def test_short_paragraphs_are_packed_into_one_chunk():
    chunks = chunk(paragraphs("One.\n\nTwo.\n\nThree."))
    assert len(chunks) == 1
    assert (chunks[0].paragraph_start, chunks[0].paragraph_end) == (1, 3)
    assert chunks[0].location() == "¶1-3"


def test_size_limit_starts_a_new_chunk():
    text = "\n\n".join("x" * 300 for _ in range(4))
    chunks = chunk(paragraphs(text), max_chars=700)
    assert [(c.paragraph_start, c.paragraph_end) for c in chunks] == [(1, 2), (3, 4)]
    assert all(len(c.text) <= 700 for c in chunks)
    assert [c.position for c in chunks] == [1, 2]


def test_pages_are_never_mixed():
    blocks = [Block("Page one.", 1, page=1), Block("Page two.", 1, page=2)]
    chunks = chunk(blocks)
    assert [c.location() for c in chunks] == ["p.1 ¶1", "p.2 ¶1"]


def test_long_paragraph_is_cut_at_sentence_ends():
    sentence = "This sentence is exactly fifty characters long ok. "
    chunks = chunk([Block(sentence * 20, 7)], max_chars=200)
    assert all(len(c.text) <= 200 for c in chunks)
    assert all(c.text.endswith("ok.") for c in chunks)
    assert {(c.paragraph_start, c.paragraph_end) for c in chunks} == {(7, 7)}


def test_sentence_longer_than_the_limit_is_hard_cut():
    chunks = chunk([Block("a" * 450, 1)], max_chars=200)
    assert [len(c.text) for c in chunks] == [200, 200, 50]


def test_location_of_single_paragraph():
    assert Chunk(1, "x", None, 4, 4).location() == "¶4"
