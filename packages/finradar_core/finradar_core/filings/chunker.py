"""Token-budgeted chunking of parsed filing sections.

Sections are consumed in priority order (``mda`` first: it carries guidance and tone)
and truncated so the concatenation stays under a total token budget. tiktoken's
``gpt-4o-mini`` encoding is used as a proxy for the OpenRouter models we call; the
budget is conservative, so small tokenizer differences do not matter.
"""

import logging

import tiktoken

logger = logging.getLogger(__name__)

SECTION_PRIORITY: tuple[str, ...] = ("mda", "risk_factors", "liquidity", "business")
MIN_USEFUL_TOKENS = 500


class TokenChunker:
    def __init__(
        self, model: str = "gpt-4o-mini", chunk_size: int = 4000, overlap: int = 200
    ) -> None:
        self.chunk_size = chunk_size
        self.overlap = overlap
        try:
            self.encoding = tiktoken.encoding_for_model(model)
        except KeyError:
            self.encoding = tiktoken.get_encoding("cl100k_base")

    def count_tokens(self, text: str) -> int:
        return len(self.encoding.encode(text))

    def chunk_text(self, text: str) -> list[str]:
        """Split ``text`` into overlapping chunks of at most ``chunk_size`` tokens."""
        tokens = self.encoding.encode(text)
        total = len(tokens)
        if total <= self.chunk_size:
            return [text]

        chunks: list[str] = []
        start = 0
        while start < total:
            end = min(start + self.chunk_size, total)
            chunk = self.encoding.decode(tokens[start:end])
            if end < total:
                cut = chunk.rfind(". ", int(len(chunk) * 0.8))
                if cut > 0:
                    chunk = chunk[: cut + 1]
                    end = start + len(self.encoding.encode(chunk))
            chunks.append(chunk.strip())
            start = end - self.overlap
            if start >= total - self.overlap:
                break
        logger.debug("split %d tokens into %d chunks", total, len(chunks))
        return chunks

    def chunk_sections(
        self, sections: dict[str, str], max_total_tokens: int | None = None
    ) -> list[str]:
        """Chunk sections by priority, truncating to stay within ``max_total_tokens``."""
        chunks_out: list[str] = []
        used = 0
        for name in SECTION_PRIORITY:
            text = sections.get(name)
            if not text:
                continue
            if max_total_tokens is not None:
                needed = self.count_tokens(text)
                if used + needed > max_total_tokens:
                    remaining = max_total_tokens - used
                    if remaining < MIN_USEFUL_TOKENS:
                        break
                    text = self.encoding.decode(self.encoding.encode(text)[:remaining])
            chunks = self.chunk_text(text)
            if chunks:
                chunks[0] = f"[SECTION: {name.upper()}]\n\n{chunks[0]}"
            chunks_out.extend(chunks)
            used += sum(self.count_tokens(c) for c in chunks)
            if max_total_tokens is not None and used >= max_total_tokens:
                break
        return chunks_out
