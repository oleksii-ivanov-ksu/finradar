from finradar_core.filings.chunker import TokenChunker


def test_short_text_is_single_chunk():
    chunker = TokenChunker(chunk_size=100)
    assert chunker.chunk_text("hello world") == ["hello world"]


def test_long_text_is_split_with_overlap():
    chunker = TokenChunker(chunk_size=50, overlap=5)
    text = "This is a sentence. " * 100
    chunks = chunker.chunk_text(text)
    assert len(chunks) > 1
    assert all(chunker.count_tokens(c) <= 50 for c in chunks)


def test_sections_are_prioritised_and_budgeted():
    chunker = TokenChunker(chunk_size=1000)
    sections = {"business": "b " * 800, "mda": "m " * 800, "risk_factors": "r " * 800}
    chunks = chunker.chunk_sections(sections, max_total_tokens=1200)
    assert chunks[0].startswith("[SECTION: MDA]")
    assert not any(c.startswith("[SECTION: BUSINESS]") for c in chunks)
    assert sum(chunker.count_tokens(c) for c in chunks) <= 1300  # markers add a few tokens
