"""Token-budgeted chunking of parsed sections (phase 1).

Contract
--------
``TokenChunker(model: str)`` with ``.chunk_sections(sections, max_total_tokens) -> list[str]``.
Sections are taken in priority order (risk_factors, mdna, liquidity, business) and truncated
so the concatenation stays under ``max_total_tokens`` (tiktoken, ``gpt-4o-mini`` encoding
as a proxy for OpenRouter models).
"""
