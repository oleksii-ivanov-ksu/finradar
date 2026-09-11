"""SEC 10-K / 10-Q HTML parser (phase 1).

Contract
--------
``SECFilingParser(html: str, filename: str = "unknown")``
    ``.extract_section(name) -> str | None`` for ``risk_factors``, ``mdna``, ``liquidity``,
    ``business``; ``.extract_all_sections() -> dict[str, str]``.

Rules carried over from the research implementation:
- table-of-contents fragments are detected and skipped;
- the *last* occurrence of an item heading wins (TOC comes first);
- whitespace is normalised so grounding can match verbatim quotes.
"""
