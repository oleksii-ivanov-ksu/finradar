from finradar_core.filings.parser import MIN_SECTION_LENGTH, SECFilingParser, html_to_text


def test_html_to_text_decodes_entities_and_nbsp():
    text = html_to_text("<p>Revenue&#8217;s&nbsp;growth&#8203;</p>")
    assert text == "Revenue’s growth"


def test_parser_finds_mda_and_liquidity_in_real_10q(aos_10q_html):
    sections = SECFilingParser(aos_10q_html, "AOS 10-Q").extract_all_sections()
    assert "mda" in sections
    assert len(sections["mda"]) >= MIN_SECTION_LENGTH
    assert "Lochinvar" in sections["mda"]


def test_parser_returns_none_for_missing_section():
    parser = SECFilingParser("<html><body>Nothing here</body></html>")
    assert parser.extract_section("risk_factors") is None
    assert parser.extract_all_sections() == {}


def test_parser_skips_table_of_contents_entry():
    toc = "Item 2. Management's Discussion and Analysis 12\n" + "Overview 13 Results 14 " * 20
    body = "\nItem 2. Management's Discussion and Analysis\n" + "Sales grew strongly. " * 200
    html = f"<html><body>{toc}{body}\nItem 3. Quantitative</body></html>"
    section = SECFilingParser(html).extract_section("mda")
    assert section is not None
    assert "Sales grew strongly" in section
