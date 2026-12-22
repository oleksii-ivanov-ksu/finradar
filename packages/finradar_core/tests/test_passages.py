"""Splitting a filing into passages, BM25 search and exact quote location."""

import pytest

from finradar_core.filings import Passage, locate_quote, search_passages, split_passages

FILING = """
<html><head><title>ignored title</title></head><body>
<ix:header><div>hidden xbrl context</div></ix:header>
<div style="display:none">hidden text</div>
<table><tr><td>Item 2.</td><td>Management Discussion</td><td>17</td></tr></table>
<p>Item 1. Financial Statements</p>
<table>
 <tr><td>(In millions)</td><td>Jul 2026</td><td>Jan 2026</td></tr>
 <tr><td>Inventories</td><td>$</td><td>31,575</td><td></td><td>$</td><td>21,403</td></tr>
 <tr><td>Growth</td><td>(19</td><td>)%</td></tr>
</table>
<div>Page <b>text</b> with <span>inline</span> parts</div><div>42</div>
<p>Item 2. Management&#8217;s Discussion</p>
<p>Sales in China declined 28&nbsp;percent because subsidies ended.</p>
<table><tr><td>&#8226;</td><td>Steel costs rose sharply.</td></tr></table>
</body></html>
"""


def test_split_keeps_structure_and_skips_hidden_text():
    passages = split_passages(FILING)
    text = "\n".join(p.text for p in passages)
    assert "hidden" not in text and "ignored title" not in text and "\n42" not in text
    assert "Inventories | $31,575 | $21,403" in text
    assert "Growth | (19)%" in text
    assert "Page text with inline parts" in text and "• Steel costs rose sharply." in text
    assert [p.index for p in passages] == list(range(len(passages)))


def test_sections_come_from_headings_not_from_the_contents_table():
    passages = split_passages(FILING)
    assert passages[0].section == ""
    china = next(p for p in passages if "China" in p.text)
    assert china.section == "Item 2. Management’s Discussion"
    assert "28 percent" in china.text


def test_long_text_is_split_without_losing_words():
    sentence = "The quick supplier delivered every wafer on time and nobody complained. "
    html = f"<p>{sentence * 100}</p><p>{'x' * 4000}</p>"
    passages = split_passages(html)
    assert all(len(p.text) <= 1600 for p in passages)
    joined = " ".join(p.text for p in passages)
    assert joined.count("wafer") == 100 and joined.count("x") == 4000


def test_continued_table_remembers_its_header():
    rows = "".join(f"<tr><td>Segment number {i}</td><td>{i}00</td></tr>" for i in range(200))
    html = f"<table><tr><td>(in thousands)</td><td>2026</td></tr>{rows}</table>"
    passages = split_passages(html)
    assert len(passages) > 1 and passages[0].header == ""
    assert all("(in thousands)" in p.header for p in passages[1:])


def test_empty_document():
    assert split_passages("") == [] and search_passages([], ["anything"]) == []


def _passages(*texts: str) -> list[Passage]:
    return [Passage(i, "", text) for i, text in enumerate(texts)]


def test_search_ranks_the_relevant_passage_first_and_matches_word_forms():
    passages = _passages(
        "We lease office space in many cities.",
        "Our suppliers face constraints and long lead times.",
        "Dividends are declared quarterly.",
    )
    found = search_passages(passages, ["supplier constraint", "lead time"])
    assert found[0].passage.index == 1 and len(found) == 1


def test_search_covers_every_phrasing():
    passages = _passages("Inventory grew.", "Tariffs hurt margins.", "Nothing else here.")
    found = search_passages(passages, ["inventory", "tariff"])
    assert {f.passage.index for f in found} == {0, 1}


@pytest.mark.parametrize("query", ["bitcoin", "", "the of and", "???", "прибуток"])
def test_search_without_matches_is_empty(query):
    assert search_passages(_passages("Sales declined in China."), [query]) == []


TEXT = "Revenue was $1,250.5 million,\nup 12% — “record” growth\xa0in the U.S.  market."


@pytest.mark.parametrize(
    ("quote", "expected"),
    [
        ("Revenue was $1,250.5 million, up 12%", "Revenue was $1,250.5 million,\nup 12%"),
        ('up 12% - "record" growth in the', "up 12% — “record” growth\xa0in the"),
        ("REVENUE WAS $1,250.5 MILLION", "Revenue was $1,250.5 million"),
        ('"growth in the U.S. market."', "growth\xa0in the U.S.  market."),
        ("Revenue was ... growth in the U.S. market", "growth\xa0in the U.S.  market"),
    ],
)
def test_locate_returns_the_documents_own_words(quote, expected):
    start, end = locate_quote(TEXT, quote)
    assert TEXT[start:end] == expected


@pytest.mark.parametrize(
    "quote",
    [
        "Revenue was $1,350.5 million",  # one digit differs
        "Revenue was $1,250",  # cut inside a number
        "evenue was $1,250.5 million",  # cut inside a word
        "250.5 million, up 12%",  # starts inside a number
        "Revenue fell to $1,250.5 million",
        "up 12%",  # too short to mean anything
        "",
        "...",
    ],
)
def test_locate_rejects_anything_not_verbatim(quote):
    assert locate_quote(TEXT, quote) is None
