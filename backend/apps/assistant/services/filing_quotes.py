"""Turn the model's passage markers into numbered, verified quotes.

The model writes ``[[a57|exact words]]``. A quote is shown only when these words stand in a
passage that was given to the model in this turn, and what is shown is the document's own
text at that place, not the model's copy. Everything else disappears from the answer.
"""

import re
from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import Any

from apps.market.models import Filing
from apps.market.services import FilingTextService
from finradar_core.filings import Passage, locate_quote

_MARKER_RE = re.compile(r"[ \t]*\[\[\s*([a-z]\d{1,5})\s*(?:\|(.*?))?\]\]", re.DOTALL)
_LEFTOVER_RE = re.compile(r"[ \t]*\[\[[^\]\n]*(?:\]\]?|$)", re.MULTILINE)


@dataclass(slots=True)
class ResolvedQuotes:
    text: str
    items: list[dict[str, Any]] = field(default_factory=list)
    dropped: int = 0


def _locate(
    handle: str, quote: str, passages: Mapping[str, tuple[Filing, Passage]]
) -> tuple[str, tuple[int, int]] | None:
    """The named passage first, then the others: a mixed-up id does not make words untrue."""
    for candidate in [handle, *(h for h in passages if h != handle)]:
        if candidate in passages and (span := locate_quote(passages[candidate][1].text, quote)):
            return candidate, span
    return None


def resolve_filing_quotes(
    answer: str, passages: Mapping[str, tuple[Filing, Passage]], first_number: int = 1
) -> ResolvedQuotes:
    result = ResolvedQuotes(text="")
    numbers: dict[tuple[str, tuple[int, int]], int] = {}

    def replace(match: re.Match) -> str:
        place = _locate(match.group(1), match.group(2) or "", passages)
        if place is None:
            result.dropped += 1
            return ""
        if place not in numbers:
            numbers[place] = first_number + len(numbers)
            filing, passage = passages[place[0]]
            start, end = place[1]
            result.items.append(
                {
                    "n": numbers[place],
                    "filing_id": str(filing.id),
                    "ticker": filing.instrument.ticker,
                    "filing_type": filing.form,
                    "filing_date": filing.filing_date.isoformat(),
                    "edgar_url": filing.edgar_url,
                    "section": passage.section,
                    "quote": " ".join(passage.text[start:end].split()),
                    "passage": passage.index,
                    "start": start,
                    "end": end,
                    "version": FilingTextService.version(filing),
                }
            )
        return f" [{numbers[place]}]"

    text = _MARKER_RE.sub(replace, answer or "")
    result.text = _LEFTOVER_RE.sub("", text).strip()
    return result
