"""SEC 10-K / 10-Q HTML parser.

Turns a filing's HTML into plain text and extracts the four sections the one-stage
pipeline reads: ``risk_factors``, ``mda``, ``liquidity``, ``business``.

Rules carried over from the research implementation (they were tuned on ~9 000 filings):

- the whole document is flattened to text once; HTML entities are decoded and
  non-breaking / zero-width spaces are normalised so quotes can be grounded later;
- a section starts at a heading match and ends at the next ``ITEM N.`` heading that
  starts a line (references like "See Item 7." mid-sentence do not count);
- the table of contents also matches the heading, so among all matches the longest
  non-TOC candidate wins, and candidates shorter than ``MIN_SECTION_LENGTH`` are ignored.
"""

import html
import logging
import re

from bs4 import BeautifulSoup

logger = logging.getLogger(__name__)

SECTION_ORDER: tuple[str, ...] = ("risk_factors", "mda", "liquidity", "business")
CRITICAL_SECTIONS: frozenset[str] = frozenset({"risk_factors", "mda"})
MIN_SECTION_LENGTH = 1500
MAX_SECTION_LENGTH = 80_000

_SECTION_PATTERNS: dict[str, tuple[str, ...]] = {
    "risk_factors": (
        r"STRATEGIC\s+RISKS\.?\s*Strategic\s+risk",
        r"ITEM\s+1A[.\s:\-–—]+RISK\s+FACTORS",
        r"Item\s+1A[.\s:\-–—]+Risk\s+Factors",
        r"ITEM\s+1A[.\s:\-–—]+\(?RISK\s+FACTORS",
        r"Item\s+1A[.\s:\-–—]+\(?Risk\s+Factors",
        r"Item\s+1A[.\s:\-–—]+Business\s+Risk",
        r"(?:^|\s{2,})RISK\s+FACTORS(?:\s*$|\s{2,})",
        r"Risk\s+Factors\s+and\s+Cautionary\s+Statements",
    ),
    "mda": (
        r"ITEM\s*7[.\s:\-]+MANAGEMENT.{0,5}S?\s+DISCUSSION\s+AND\s+ANALYSIS",
        r"ITEM\s*7[.\s:\-]+Management.{0,5}s?\s+Discussion\s+and\s+Analysis",
        r"ITEM\s*2[.\s:\-]+MANAGEMENT.{0,5}S?\s+DISCUSSION\s+AND\s+ANALYSIS",
        r"ITEM\s*2[.\s:\-]+Management.{0,5}s?\s+Discussion\s+and\s+Analysis",
        r"Management.{0,5}s?\s+Discussion\s+and\s+Analysis\s+of\s+Financial",
        r"FINANCIAL\s+REVIEW\s+Results\s+of\s+Operations",
        r"Financial\s+Review\s+Results\s+of\s+Operations",
    ),
    "liquidity": (
        r"Liquidity\s+and\s+Capital\s+Resources",
        r"LIQUIDITY\s+AND\s+CAPITAL\s+RESOURCES",
        r"Financial\s+Condition,?\s+Liquidity",
    ),
    "business": (
        r"ITEM\s*1[.\s:\-]+BUSINESS",
        r"ITEM\s*1[.\s:\-]+Business",
    ),
}

_NEXT_ITEM_HEADING = re.compile(r"(?:^|\n)\s*ITEM\s+\d+[A-Z]?\.\s*[A-Z]", re.IGNORECASE)
_TOC_PATTERN = re.compile(r"[A-Za-z]{3,}\s*\d{1,3}(?=[A-Z]|\s|$)")
_HEADING_SKIP = 500  # characters skipped before searching for the next heading


def html_to_text(html_content: str) -> str:
    """Flatten filing HTML to text with entities decoded and odd whitespace normalised."""
    soup = BeautifulSoup(html_content, "html.parser")
    text = html.unescape(soup.get_text())
    return text.replace("\xa0", " ").replace("\u200b", "")


def _looks_like_toc(text: str) -> bool:
    """A table of contents is a run of 'Heading 42' pairs; real prose is not."""
    return len(_TOC_PATTERN.findall(text[:2000])) > 10


class SECFilingParser:
    """Parse one filing. Construct once per document; ``text`` is the flattened body."""

    def __init__(self, html_content: str, filename: str = "unknown") -> None:
        self.filename = filename
        self.text = html_to_text(html_content)

    def extract_section(self, section_name: str) -> str | None:
        """Return the best candidate for ``section_name`` or ``None`` when not found."""
        key = section_name.lower()
        patterns = _SECTION_PATTERNS.get(key, (section_name,))

        for pattern in patterns:
            candidates = [
                self._candidate_at(match.start())
                for match in re.finditer(pattern, self.text, re.IGNORECASE)
            ]
            best = self._pick_best(candidates)
            if best is not None:
                logger.debug("section %s found (%d chars) in %s", key, len(best), self.filename)
                return best

        level = logging.WARNING if key in CRITICAL_SECTIONS else logging.DEBUG
        logger.log(level, "section %s not found in %s", key, self.filename)
        return None

    def extract_all_sections(self) -> dict[str, str]:
        """All known sections that were found, keyed by section name."""
        found: dict[str, str] = {}
        for key in SECTION_ORDER:
            content = self.extract_section(key)
            if content:
                found[key] = content
        return found

    def _candidate_at(self, start: int) -> str:
        tail = self.text[start + _HEADING_SKIP :]
        next_heading = _NEXT_ITEM_HEADING.search(tail)
        if next_heading:
            end = start + _HEADING_SKIP + next_heading.start()
        else:
            end = start + MAX_SECTION_LENGTH
        return self.text[start:end].strip()

    @staticmethod
    def _pick_best(candidates: list[str]) -> str | None:
        """Prefer non-TOC candidates; among equals prefer the longest; enforce a minimum."""
        best: str | None = None
        best_is_toc = True
        for candidate in candidates:
            is_toc = _looks_like_toc(candidate)
            better_class = not is_toc and best_is_toc
            same_class_longer = is_toc == best_is_toc and len(candidate) > len(best or "")
            if better_class or same_class_longer:
                best, best_is_toc = candidate, is_toc
        if best is None or len(best) < MIN_SECTION_LENGTH:
            return None
        return best
