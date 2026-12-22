"""SEC filing text processing: parser -> chunker -> grounding validator."""

from finradar_core.filings.chunker import TokenChunker
from finradar_core.filings.grounding import (
    DEFAULT_THRESHOLD,
    GroundingResult,
    GroundingSummary,
    GroundingValidator,
    normalize,
)
from finradar_core.filings.parser import SECFilingParser, html_to_text
from finradar_core.filings.passages import (
    PASSAGES_VERSION,
    Passage,
    ScoredPassage,
    locate_quote,
    search_passages,
    split_passages,
)

__all__ = [
    "DEFAULT_THRESHOLD",
    "PASSAGES_VERSION",
    "GroundingResult",
    "GroundingSummary",
    "GroundingValidator",
    "Passage",
    "SECFilingParser",
    "ScoredPassage",
    "TokenChunker",
    "html_to_text",
    "locate_quote",
    "normalize",
    "search_passages",
    "split_passages",
]
