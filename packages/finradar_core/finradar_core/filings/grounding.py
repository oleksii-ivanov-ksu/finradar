"""Quote grounding: is a quote *really* in the document? (phase 1)

Contract
--------
``GroundingValidator(threshold: float = 90.0)``
    ``.set_document(text)`` normalises and caches the document;
    ``.check_quote(quote) -> GroundingResult(grounded: bool, score: float, method: str)``.

Rules (dissertation method, §1.1):
- normalise both sides (whitespace, quotes, dashes, case);
- short quotes (< 40 chars) require an exact substring match;
- longer quotes use ``rapidfuzz.fuzz.partial_ratio`` against the threshold;
- "not grounded -> does not exist": callers drop the quote and log an incident.
"""
