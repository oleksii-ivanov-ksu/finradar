"""One-stage view generator: filing text + quantitative context → one investment view.

One LLM call, no intermediate fact layer. Grounding is still applied to the model's
``supporting_quotes`` so the view carries only quotes that literally occur in the filing.
The JSON contract below is frozen — the frontend, the DB and the research corpus all
share it.
"""

import logging
from dataclasses import asdict, dataclass

from pydantic import BaseModel, Field, field_validator
from tenacity import retry, retry_if_exception_type, stop_after_attempt, wait_exponential

from finradar_core.filings.chunker import TokenChunker
from finradar_core.filings.grounding import (
    DEFAULT_THRESHOLD,
    GroundingResult,
    GroundingSummary,
    GroundingValidator,
)
from finradar_core.pipeline.llm import (
    ChatClient,
    LLMTruncatedError,
    TransientLLMError,
    parse_json_lenient,
)

logger = logging.getLogger(__name__)

ARCHITECTURE_ID = "one_stage"
PROMPT_VERSION = "one_stage_v1"
VIEW_BPS_MIN, VIEW_BPS_MAX = -300, 300
CONFIDENCE_LABELS = ("high", "medium", "low")

SYSTEM_PROMPT = """You are a financial analyst. You read a company's SEC filing and \
some quantitative context, and you produce ONE forward-looking investment view: the \
expected excess return of the stock next quarter, in basis points.

Rules:
- Output STRICT JSON matching the schema. No prose outside JSON.
- view_bps: integer in [-300, 300]. Positive = expected outperformance.
- confidence: "high", "medium", or "low".
- reasoning: 2-3 sentences naming the specific drivers behind the number.
- supporting_quotes: 1-3 SHORT verbatim fragments (<=160 chars each) copied EXACTLY \
from the filing text that justify the view. Copy word for word; do not paraphrase. \
If you cannot support the view with real text, lower confidence rather than invent quotes.
- Do NOT fabricate. Every quote must be findable by exact search in the filing."""

USER_PROMPT = """Produce an investment view for {ticker} ({sector}) as of {view_date}.

Quantitative context (point-in-time):
- Triggered by: {trigger_filing_type} filed {trigger_filing_date}
- EPS surprise: {eps_surprise}
- Revenue surprise: {revenue_surprise}
- Analyst dispersion: {dispersion}
- 1M / 3M price return: {ret1m} / {ret3m}
- 60d volatility: {vol}

Filing text (Risk Factors / MD&A / Liquidity / Business):
{filing_text}

Return JSON: {{"view_bps": int, "confidence": "high|medium|low", "reasoning": str, "supporting_quotes": [str, ...]}}
"""


class SingleStageView(BaseModel):
    """The frozen output contract of the one-stage pipeline."""

    view_bps: int = Field(description="Expected next-quarter excess return, bps, clamped")
    confidence: str = Field(description="high | medium | low (model self-assessment)")
    reasoning: str = Field(min_length=10, description="2-3 sentences naming the drivers")
    supporting_quotes: list[str] = Field(default_factory=list)

    @field_validator("view_bps", mode="before")
    @classmethod
    def _clamp(cls, value: object) -> int:
        try:
            return max(VIEW_BPS_MIN, min(VIEW_BPS_MAX, int(round(float(value)))))  # type: ignore[arg-type]
        except (TypeError, ValueError):
            return 0

    @field_validator("confidence", mode="before")
    @classmethod
    def _confidence(cls, value: object) -> str:
        label = str(value).strip().lower()
        return label if label in CONFIDENCE_LABELS else "medium"

    @field_validator("supporting_quotes", mode="before")
    @classmethod
    def _quotes(cls, value: object) -> list[str]:
        if not isinstance(value, list):
            return []
        return [str(q).strip() for q in value if str(q).strip()]


@dataclass(frozen=True, slots=True)
class QuantContext:
    """Point-in-time-safe numbers that accompany the filing text. ``None`` renders as n/a."""

    sector: str | None = None
    view_date: str | None = None
    eps_surprise_pct: float | None = None
    revenue_surprise_pct: float | None = None
    dispersion: float | None = None
    price_return_1m: float | None = None
    price_return_3m: float | None = None
    price_volatility_60d: float | None = None


@dataclass(frozen=True, slots=True)
class GenerationResult:
    view: SingleStageView  # quotes already filtered to grounded ones
    raw_quotes: list[str]
    grounding_results: list[GroundingResult]
    grounding: GroundingSummary
    input_tokens: int
    output_tokens: int
    model: str
    prompt_version: str = PROMPT_VERSION
    architecture_id: str = ARCHITECTURE_ID

    def as_record(self) -> dict:
        """Serialisable record mirroring the research corpus layout."""
        return {
            **self.view.model_dump(),
            "grounding": self.grounding.as_dict(),
            "model": self.model,
            "prompt_version": self.prompt_version,
            "architecture_id": self.architecture_id,
            "input_tokens": self.input_tokens,
            "output_tokens": self.output_tokens,
        }


def _fmt(value: float | str | None, suffix: str = "") -> str:
    return f"{value}{suffix}" if value is not None else "n/a"


def build_user_prompt(
    ticker: str,
    filing_type: str,
    filing_date: str,
    filing_text: str,
    quant: QuantContext,
) -> str:
    return USER_PROMPT.format(
        ticker=ticker,
        sector=_fmt(quant.sector),
        view_date=_fmt(quant.view_date),
        trigger_filing_type=filing_type,
        trigger_filing_date=filing_date,
        eps_surprise=_fmt(quant.eps_surprise_pct, "%"),
        revenue_surprise=_fmt(quant.revenue_surprise_pct, "%"),
        dispersion=_fmt(quant.dispersion),
        ret1m=_fmt(quant.price_return_1m, "%"),
        ret3m=_fmt(quant.price_return_3m, "%"),
        vol=_fmt(quant.price_volatility_60d, "%"),
        filing_text=filing_text,
    )


class SingleStageGenerator:
    """Single LLM call: (parsed sections + quant context) → grounded :class:`SingleStageView`."""

    def __init__(
        self,
        client: ChatClient,
        model: str,
        *,
        temperature: float = 0.3,
        max_tokens: int = 1500,
        max_input_tokens: int = 80_000,
        grounding_threshold: float = DEFAULT_THRESHOLD,
        chunker: TokenChunker | None = None,
    ) -> None:
        self._client = client
        self.model = model
        self.temperature = temperature
        self.max_tokens = max_tokens
        self.max_input_tokens = max_input_tokens
        self.grounding_threshold = grounding_threshold
        self._chunker = chunker or TokenChunker()

    def filing_text_from_sections(self, sections: dict[str, str]) -> str:
        """Concatenate prioritised, token-budgeted chunks of the parsed sections."""
        return "\n\n".join(
            self._chunker.chunk_sections(sections, max_total_tokens=self.max_input_tokens)
        )

    def generate(
        self,
        ticker: str,
        sections: dict[str, str],
        filing_type: str,
        filing_date: str,
        quant: QuantContext,
    ) -> GenerationResult | None:
        """Return a grounded view, or ``None`` when the filing has no usable text."""
        filing_text = self.filing_text_from_sections(sections)
        if not filing_text:
            logger.warning("no usable sections for %s %s %s", ticker, filing_type, filing_date)
            return None

        prompt = build_user_prompt(ticker, filing_type, filing_date, filing_text, quant)
        result = self._call(prompt)
        raw_view = SingleStageView(**parse_json_lenient(result.text))

        validator = GroundingValidator(threshold=self.grounding_threshold)
        validator.set_document(filing_text)
        kept, results, summary = validator.filter_quotes(raw_view.supporting_quotes)
        if summary.dropped:
            logger.info(
                "dropped %d ungrounded quote(s) for %s %s",
                summary.dropped,
                ticker,
                filing_date,
                extra={"ticker": ticker, "filing_date": filing_date, "quant": asdict(quant)},
            )
        view = raw_view.model_copy(update={"supporting_quotes": kept})
        return GenerationResult(
            view=view,
            raw_quotes=raw_view.supporting_quotes,
            grounding_results=results,
            grounding=summary,
            input_tokens=result.usage.input_tokens,
            output_tokens=result.usage.output_tokens,
            model=self.model,
        )

    @retry(
        retry=retry_if_exception_type(TransientLLMError),
        wait=wait_exponential(multiplier=2, min=5, max=60),
        stop=stop_after_attempt(5),
        reraise=True,
    )
    def _call(self, user_prompt: str):
        result = self._client.complete(
            model=self.model,
            system=SYSTEM_PROMPT,
            user=user_prompt,
            temperature=self.temperature,
            max_tokens=self.max_tokens,
            json_mode=True,
        )
        if not result.text:
            raise TransientLLMError("empty content")
        if result.finish_reason == "length":
            raise LLMTruncatedError(f"truncated at max_tokens={self.max_tokens}")
        return result
