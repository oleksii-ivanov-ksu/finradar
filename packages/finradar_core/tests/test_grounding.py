from finradar_core.filings.grounding import GroundingValidator, normalize
from finradar_core.filings.parser import SECFilingParser


def test_normalize_unifies_typography_and_whitespace():
    assert normalize("Company’s “growth”  —  strong") == 'company\'s "growth" - strong'


def test_exact_and_fuzzy_and_rejected_quotes():
    validator = GroundingValidator(threshold=90)
    validator.set_document(
        "We are raising our earnings guidance for the full year to between $2.85 and $2.95 per share."
    )
    assert validator.check_quote("raising our earnings guidance").method == "exact"
    fuzzy = validator.check_quote(
        "We are raising our earnings guidance for the full year to between $2.85 and $2.96"
    )
    assert fuzzy.grounded and fuzzy.method == "fuzzy"
    assert not validator.check_quote("we are cutting guidance sharply").grounded
    assert validator.check_quote("").method == "empty"


def test_short_quote_requires_exact_match():
    validator = GroundingValidator()
    validator.set_document("The quick brown fox jumps over the lazy dog.")
    assert not validator.check_quote("quick brown fix").grounded


def test_research_corpus_quotes_are_grounded_in_the_real_filing(aos_10q_html, aos_view):
    sections = SECFilingParser(aos_10q_html).extract_all_sections()
    validator = GroundingValidator(threshold=aos_view["grounding"]["threshold"])
    validator.set_document("\n\n".join(sections.values()))
    kept, _, summary = validator.filter_quotes(aos_view["supporting_quotes"])
    assert summary.grounded == aos_view["grounding"]["grounded"]
    assert kept == aos_view["supporting_quotes"]
