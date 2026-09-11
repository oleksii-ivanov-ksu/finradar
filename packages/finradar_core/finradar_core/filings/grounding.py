"""Quote grounding: does a quote really occur in the document?

Third validation level of the method (syntax → schema → grounding). Every quote the LLM
returns is checked against the filing text. Rule: **not grounded → does not exist** —
callers drop the quote and record an incident.

Matching runs on normalised text because parsed HTML differs from what the model saw:
non-breaking spaces, typographic quotes and dashes, soft hyphens, line breaks.
Short quotes must match exactly (fuzzy matching on short strings gives false positives);
longer ones may match fuzzily above ``threshold``.
"""

import re
import unicodedata
from dataclasses import dataclass

from rapidfuzz import fuzz

MIN_FUZZY_QUOTE_LEN = 30
DEFAULT_THRESHOLD = 90.0

_CHAR_MAP = str.maketrans(
    {
        "\u2018": "'",
        "\u2019": "'",
        "\u201a": "'",
        "\u201b": "'",
        "\u201c": '"',
        "\u201d": '"',
        "\u201e": '"',
        "\u201f": '"',
        "\u2013": "-",
        "\u2014": "-",
        "\u2012": "-",
        "\u2015": "-",
        "\u2212": "-",
        "\u00a0": " ",
        "\u2009": " ",
        "\u202f": " ",
        "\u2002": " ",
        "\u00ad": None,  # soft hyphen
        "\u200b": None,  # zero-width space
    }
)
_WS_RE = re.compile(r"\s+")


def normalize(text: str) -> str:
    """Normalise text for robust quote matching (NFKC, ASCII punctuation, lower, one space)."""
    if not text:
        return ""
    text = unicodedata.normalize("NFKC", text).translate(_CHAR_MAP).lower()
    return _WS_RE.sub(" ", text).strip()


@dataclass(frozen=True, slots=True)
class GroundingResult:
    grounded: bool
    score: float  # 100 for an exact match, else the best fuzzy score
    method: str  # "exact" | "fuzzy" | "none" | "empty"


@dataclass(frozen=True, slots=True)
class GroundingSummary:
    total_quotes: int
    grounded: int
    dropped: int
    threshold: float

    def as_dict(self) -> dict[str, float | int]:
        return {
            "total_quotes": self.total_quotes,
            "grounded": self.grounded,
            "dropped": self.dropped,
            "threshold": self.threshold,
        }


class GroundingValidator:
    """Verify that quotes literally occur in a document set via :meth:`set_document`."""

    def __init__(self, threshold: float = DEFAULT_THRESHOLD) -> None:
        self.threshold = threshold
        self._doc_norm: str | None = None

    def set_document(self, document_text: str) -> None:
        self._doc_norm = normalize(document_text)

    def check_quote(self, quote: str) -> GroundingResult:
        if self._doc_norm is None:
            raise RuntimeError("set_document() must be called before check_quote()")
        quote_norm = normalize(quote)
        if not quote_norm:
            return GroundingResult(False, 0.0, "empty")
        if quote_norm in self._doc_norm:
            return GroundingResult(True, 100.0, "exact")
        if len(quote_norm) < MIN_FUZZY_QUOTE_LEN:
            return GroundingResult(False, 0.0, "none")
        score = float(fuzz.partial_ratio(quote_norm, self._doc_norm))
        if score >= self.threshold:
            return GroundingResult(True, score, "fuzzy")
        return GroundingResult(False, score, "none")

    def filter_quotes(
        self, quotes: list[str]
    ) -> tuple[list[str], list[GroundingResult], GroundingSummary]:
        """Keep grounded quotes only; return kept quotes, per-quote results and a summary."""
        results = [self.check_quote(q) for q in quotes]
        kept = [q for q, r in zip(quotes, results, strict=True) if r.grounded]
        summary = GroundingSummary(
            total_quotes=len(quotes),
            grounded=len(kept),
            dropped=len(quotes) - len(kept),
            threshold=self.threshold,
        )
        return kept, results, summary
