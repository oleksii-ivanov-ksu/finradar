"""Search over the full text of one filing and exact location of quotes in it.

Serves questions a person asks about a report ("what do they say about inventories?").
It is separate from the one-stage pipeline: nothing here feeds a view or a weight.

- :func:`split_passages` keeps the block structure of the HTML (paragraphs, table rows), so
  neighbouring cells do not run together as they do in the flattened pipeline text;
- :func:`search_passages` ranks passages with BM25 — no embeddings, reproducible offline;
- :func:`locate_quote` returns where a quote stands in a passage. Unlike the pipeline's
  fuzzy grounding it accepts exact matches only (after typography and whitespace are
  normalised): one changed digit makes a different statement.
"""

import math
import re
import unicodedata
from collections import Counter
from collections.abc import Iterator, Sequence
from dataclasses import dataclass

from bs4 import BeautifulSoup, Comment, NavigableString, Tag

from finradar_core.filings.grounding import normalize

PASSAGES_VERSION = "passages_v1"  # change when splitting changes: saved positions depend on it
TARGET_CHARS = 900
MAX_CHARS = 1500
MIN_QUOTE_CHARS = 12
TABLE_HEADER_ROWS = 3

_BLOCK_TAGS = frozenset(
    "address article aside blockquote body br center dd div dl dt fieldset footer form h1 h2 h3 "
    "h4 h5 h6 header hr html li main nav ol p pre section ul".split()
)
_SKIP_TAGS = frozenset({"script", "style", "head", "ix:header", "noscript", "template"})
_HIDDEN_RE = re.compile(r"display\s*:\s*none", re.IGNORECASE)
_ITEM_RE = re.compile(r"^(?:part\s+i{1,3}\b.{0,12})?item\s*\d{1,2}[a-c]?\b", re.IGNORECASE)
_PAGE_FURNITURE_RE = re.compile(r"^(?:\d{1,4}|table of contents|[-–—•\s]+)$", re.IGNORECASE)
_SENTENCE_END_RE = re.compile(r"(?<=[.;!?])\s+(?=[A-Z(“\"])")
_TOKEN_RE = re.compile(r"[a-z][a-z&'\-]*[a-z]|\d+(?:[.,]\d+)*")
_ELLIPSIS_RE = re.compile(r"\s*(?:\[?…\]?|\[?\.{3,}\]?)\s*")
_STOP_WORDS = frozenset(
    "a about an and any are as at be been but by can could did do does for from had has have how "
    "if in into is it its may more most no not of on or other our over report say says should "
    "so such than that the their them these they this those to under was we were what when "
    "where which who will with would company".split()
)


@dataclass(frozen=True, slots=True)
class Passage:
    index: int
    section: str  # the latest "Item N. …" heading above the passage, "" before the first one
    text: str
    header: str = ""  # first rows of the table when the passage continues it


@dataclass(frozen=True, slots=True)
class ScoredPassage:
    passage: Passage
    score: float


@dataclass(frozen=True, slots=True)
class _Line:
    text: str
    table: int | None = None  # number of the table the row belongs to


# --- splitting ----------------------------------------------------------------------------


def _clean(text: str) -> str:
    text = text.replace("\u200b", "").replace("\u00ad", "")
    return re.sub(r"\s+", " ", text).strip()


def _row_text(row: Tag) -> str:
    """Cells joined with ' | '; currency signs, brackets and % rejoin their number."""
    cells: list[str] = []
    for cell in row.find_all(["td", "th"], recursive=False):
        value = _clean(cell.get_text(" " if cell.find(["div", "p", "br"]) else ""))
        if not value:
            continue
        if cells and (value[0] in ")%" or cells[-1] in {"$", "(", "$("}):
            cells[-1] += value
        else:
            cells.append(value)
    if len(cells) == 2 and len(cells[0]) <= 3 and not cells[0].isalnum():  # bullet layout
        return " ".join(cells)
    return " | ".join(cells)


def _is_hidden(tag: Tag) -> bool:
    return tag.name in _SKIP_TAGS or bool(_HIDDEN_RE.search(tag.get("style") or ""))


def _lines(root: Tag) -> Iterator[_Line]:
    """Paragraphs and table rows in document order (iterative: filings nest deeply)."""
    buffer: list[str] = []
    tables = 0
    flush = object()
    stack: list[object] = [root]

    def drain() -> Iterator[_Line]:
        text = _clean("".join(buffer))
        buffer.clear()
        if text:
            yield _Line(text)

    while stack:
        node = stack.pop()
        if node is flush:
            yield from drain()
        elif isinstance(node, NavigableString):
            if not isinstance(node, Comment):
                buffer.append(str(node))
        elif isinstance(node, Tag) and not _is_hidden(node):
            if node.name == "table":
                yield from drain()
                tables += 1
                for row in node.find_all("tr"):
                    if row.find("table") is None and (text := _row_text(row)):
                        yield _Line(text, tables)
                continue
            if node.name in _BLOCK_TAGS:
                yield from drain()
                stack.append(flush)
            stack.extend(reversed(node.contents))
    yield from drain()


def _section_heading(line: str) -> str | None:
    """'Item 2. MD&A' headings; contents rows end with a page number and do not count."""
    heading = line.replace(" | ", " ")
    if (
        len(heading) > 200
        or not _ITEM_RE.match(heading)
        or re.search(r"\s\d{1,3}(?:\s*[-–]\s*\d{1,3})?$", heading)
    ):
        return None
    if re.match(r"item\s*\d+[a-c]?\s+(?:of|in|and|to|above|below)\b", heading, re.IGNORECASE):
        return None  # a cross-reference that happens to start a line
    return heading[:120]


def _split_long(text: str) -> list[str]:
    if len(text) <= MAX_CHARS:
        return [text]
    pieces, current = [], ""
    for sentence in _SENTENCE_END_RE.split(text):
        while len(sentence) > MAX_CHARS:  # no sentence ends at all: cut at a space
            cut = sentence.rfind(" ", 0, MAX_CHARS)
            cut = cut if cut > 0 else MAX_CHARS
            if current:
                pieces.append(current)
                current = ""
            pieces.append(sentence[:cut])
            sentence = sentence[cut:].strip()
        if current and len(current) + len(sentence) + 1 > MAX_CHARS:
            pieces.append(current)
            current = sentence
        else:
            current = f"{current} {sentence}".strip()
    return [*pieces, current] if current else pieces


def _looks_like_title(line: str) -> bool:
    return len(line) <= 120 and line[-1] not in ".;,:" and " | " not in line


def split_passages(html_content: str) -> list[Passage]:
    """Split a filing into passages of roughly ``TARGET_CHARS`` in document order."""
    soup = BeautifulSoup(html_content, "html.parser")
    passages: list[Passage] = []
    current: list[str] = []
    section = header = ""
    table: int | None = None
    table_rows: list[str] = []

    def close() -> None:
        nonlocal header
        if current:
            passages.append(Passage(len(passages), section, "\n".join(current), header))
            current.clear()
        header = ""

    for line in _lines(soup):
        if _PAGE_FURNITURE_RE.match(line.text):
            continue
        heading = _section_heading(line.text)
        if heading:
            close()
            section = heading
        if line.table != table:
            table, table_rows = line.table, []
        size = sum(map(len, current))
        if size >= TARGET_CHARS // 3 and line.table is None and _looks_like_title(line.text):
            close()  # a title belongs to the text below it
        for piece in _split_long(line.text):
            size = sum(map(len, current))
            limit = MAX_CHARS if line.table is not None else TARGET_CHARS
            if current and size + len(piece) > limit:
                close()
                if len(table_rows) > TABLE_HEADER_ROWS:
                    header = "\n".join(table_rows[:TABLE_HEADER_ROWS])[:400]
            current.append(piece)
        if line.table is not None:
            table_rows.append(line.text)
    close()
    return passages


# --- search -------------------------------------------------------------------------------


def _stem(token: str) -> str:
    """Crude English stemming: enough to match 'supplier' forms, no dependency."""
    if token[0].isdigit() or len(token) <= 4:
        return token
    for suffix, replacement in (("ies", "y"), ("ing", ""), ("ed", ""), ("es", ""), ("s", "")):
        if token.endswith(suffix) and not token.endswith("ss"):
            base = token[: -len(suffix)] + replacement
            if len(base) >= 4:
                return base.rstrip("e") if len(base) > 4 else base
    return token.rstrip("e") if len(token) > 5 else token


def _tokens(text: str) -> list[str]:
    return [_stem(t) for t in _TOKEN_RE.findall(normalize(text)) if t not in _STOP_WORDS]


def search_passages(
    passages: Sequence[Passage], queries: Sequence[str], limit: int = 8
) -> list[ScoredPassage]:
    """BM25 over passages for several phrasings of one question; empty when nothing matches.

    Each phrasing is scaled by its own best score, so a rare synonym still brings its passage.
    """
    k1, b = 1.4, 0.7
    documents = [Counter(_tokens(f"{p.section} {p.header} {p.text}")) for p in passages]
    if not documents:
        return []
    lengths = [sum(d.values()) for d in documents]
    average = (sum(lengths) / len(lengths)) or 1.0
    frequency = Counter(term for d in documents for term in d)
    totals = [0.0] * len(documents)
    for query in queries:
        terms = set(_tokens(query))
        scores = [0.0] * len(documents)
        for term in terms:
            if not frequency[term]:
                continue
            idf = math.log(1 + (len(documents) - frequency[term] + 0.5) / (frequency[term] + 0.5))
            for i, document in enumerate(documents):
                if tf := document[term]:
                    norm = k1 * (1 - b + b * lengths[i] / average)
                    scores[i] += idf * tf * (k1 + 1) / (tf + norm)
        best = max(scores)
        if best <= 0:
            continue
        for i, score in enumerate(scores):
            scaled = score / best
            totals[i] = max(totals[i], scaled) + 0.3 * min(totals[i], scaled)
    ranked = sorted(range(len(documents)), key=lambda i: (-totals[i], i))
    return [ScoredPassage(passages[i], totals[i]) for i in ranked[:limit] if totals[i] > 0]


# --- quotes -------------------------------------------------------------------------------


def _normalize_with_offsets(text: str) -> tuple[str, list[int]]:
    """``normalize`` character by character, remembering where each character came from."""
    out: list[str] = []
    offsets: list[int] = []
    for position, char in enumerate(text):
        if char.isspace() or unicodedata.normalize("NFKC", char).isspace():
            if out and out[-1] != " ":
                out.append(" ")
                offsets.append(position)
            continue
        for piece in normalize(char):
            out.append(piece)
            offsets.append(position)
    return "".join(out), offsets


def locate_quote(text: str, quote: str) -> tuple[int, int] | None:
    """``(start, end)`` of ``quote`` in ``text``, or ``None`` when it is not there verbatim.

    A quote shortened with an ellipsis is located by its longest unbroken part.
    """
    wanted = max((normalize(part) for part in _ELLIPSIS_RE.split(quote)), key=len, default="")
    wanted = wanted.strip(" \"'|")
    if len(wanted) < MIN_QUOTE_CHARS:
        return None
    haystack, offsets = _normalize_with_offsets(text)
    at = 0
    while (at := haystack.find(wanted, at)) != -1:
        stop = at + len(wanted)
        before = haystack[at - 1] if at else " "
        after = haystack[stop] if stop < len(haystack) else " "
        inside_number = (
            wanted[-1].isdigit() and re.match(r"\d|[.,]\d", haystack[stop : stop + 2]) is not None
        ) or (wanted[0].isdigit() and re.search(r"\d[.,]?$", haystack[max(0, at - 2) : at]))
        inside_word = (wanted[0].isalpha() and before.isalpha()) or (
            wanted[-1].isalpha() and after.isalpha()
        )
        if not inside_number and not inside_word:
            return offsets[at], offsets[stop - 1] + 1
        at += 1
    return None
