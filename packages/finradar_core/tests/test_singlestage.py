import json

import pytest

from finradar_core.filings.parser import SECFilingParser
from finradar_core.pipeline.llm import ChatResult, ChatUsage, LLMTruncatedError, parse_json_lenient
from finradar_core.pipeline.singlestage import (
    ARCHITECTURE_ID,
    QuantContext,
    SingleStageGenerator,
    SingleStageView,
    build_user_prompt,
)


class FakeClient:
    def __init__(self, text: str, finish_reason: str | None = "stop") -> None:
        self.text = text
        self.finish_reason = finish_reason
        self.calls: list[dict] = []

    def complete(self, **kwargs) -> ChatResult:
        self.calls.append(kwargs)
        return ChatResult(
            text=self.text, finish_reason=self.finish_reason, usage=ChatUsage(1200, 80)
        )


def test_view_schema_clamps_and_coerces():
    view = SingleStageView(
        view_bps="450",
        confidence="HIGH!",
        reasoning="Strong guidance raise",
        supporting_quotes=["a", "", 3],
    )
    assert view.view_bps == 300
    assert view.confidence == "medium"
    assert view.supporting_quotes == ["a", "3"]


def test_parse_json_lenient_handles_fences_and_prose():
    assert parse_json_lenient('```json\n{"a": 1}\n```') == {"a": 1}
    assert parse_json_lenient('Sure! {"a": 2} hope this helps') == {"a": 2}
    with pytest.raises(json.JSONDecodeError):
        parse_json_lenient("no json here")


def test_prompt_renders_missing_quant_as_na():
    prompt = build_user_prompt(
        "AOS", "10-Q", "2012-11-06", "text", QuantContext(eps_surprise_pct=25.0)
    )
    assert "EPS surprise: 25.0%" in prompt
    assert "Revenue surprise: n/a" in prompt
    assert "Filing text (Risk Factors / MD&A / Liquidity / Business):\ntext" in prompt


def test_generator_grounds_quotes_and_drops_fabricated_ones(aos_10q_html, aos_view):
    fabricated = "We expect to lose every customer next year."
    payload = {
        **{k: aos_view[k] for k in ("view_bps", "confidence", "reasoning")},
        "supporting_quotes": [*aos_view["supporting_quotes"], fabricated],
    }
    client = FakeClient(json.dumps(payload))
    generator = SingleStageGenerator(client, model="test-model", max_input_tokens=20_000)
    sections = SECFilingParser(aos_10q_html).extract_all_sections()

    result = generator.generate(
        "AOS",
        sections,
        "10-Q",
        "2012-11-06",
        QuantContext(sector="Industrials", view_date="2012-11-07"),
    )

    assert result is not None
    assert result.view.view_bps == aos_view["view_bps"]
    assert fabricated not in result.view.supporting_quotes
    assert result.grounding.dropped == 1
    assert result.grounding.grounded == len(aos_view["supporting_quotes"])
    assert result.architecture_id == ARCHITECTURE_ID
    assert client.calls[0]["json_mode"] is True
    assert "AOS (Industrials)" in client.calls[0]["user"]
    record = result.as_record()
    assert record["grounding"]["dropped"] == 1 and record["model"] == "test-model"


def test_generator_returns_none_without_sections():
    generator = SingleStageGenerator(FakeClient("{}"), model="m")
    assert generator.generate("X", {}, "10-K", "2020-01-01", QuantContext()) is None


def test_truncated_output_is_not_retried():
    client = FakeClient('{"view_bps": 1', finish_reason="length")
    generator = SingleStageGenerator(client, model="m")
    with pytest.raises(LLMTruncatedError):
        generator.generate("X", {"mda": "text " * 500}, "10-K", "2020-01-01", QuantContext())
    assert len(client.calls) == 1
