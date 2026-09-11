# One-stage pipeline — prompts and parameters (ported from research `src/singlestage/singlestage.py`)

Parameters: `temperature = 0.3`, `max_tokens = 1500`, `response_format = json_object`,
`max_input_tokens = 80_000` (sections chunked by priority), grounding threshold `90`,
retries with exponential backoff on rate-limit / connection errors, `LLMTruncatedError` when
`finish_reason == "length"`. Model via OpenRouter (research used
`google/gemini-2.5-flash` and `x-ai/grok-4.1-fast`); the model id and prompt hash are
stored on `MethodRun`.

## System prompt

```
You are a financial analyst. You read a company's SEC filing and some quantitative
context, and you produce ONE forward-looking investment view: the expected excess return
of the stock next quarter, in basis points.

Rules:
- Output STRICT JSON matching the schema. No prose outside JSON.
- view_bps: integer in [-300, 300]. Positive = expected outperformance.
- confidence: "high", "medium", or "low".
- reasoning: 2-3 sentences naming the specific drivers behind the number.
- supporting_quotes: 1-3 SHORT verbatim fragments (<=160 chars each) copied EXACTLY
  from the filing text that justify the view. Copy word for word; do not paraphrase.
  If you cannot support the view with real text, lower confidence rather than invent quotes.
- Do NOT fabricate. Every quote must be findable by exact search in the filing.
```

## User prompt template

```
Produce an investment view for {ticker} ({sector}) as of {view_date}.

Quantitative context (point-in-time):
- Triggered by: {trigger_filing_type} filed {trigger_filing_date}
- EPS surprise: {eps_surprise}
- Revenue surprise: {revenue_surprise}
- Analyst dispersion: {dispersion}
- 1M / 3M price return: {ret1m} / {ret3m}
- 60d volatility: {vol}

Filing text (Risk Factors / MD&A / Liquidity / Business):
{filing_text}

Return JSON: {"view_bps": int, "confidence": "high|medium|low", "reasoning": str, "supporting_quotes": [str, ...]}
```

Missing quant values are rendered as `n/a`, never as `0`.

## Output record (as stored by the research corpus, `data/v2/views_singlestage/<TICKER>/view_<date>_<period>.json`)

```json
{
  "ticker": "AOS", "view_date": "2012-11-07", "fiscal_period": "Q3_2012",
  "filing_type": "10-Q", "filing_date": "2012-11-06",
  "view_bps": 100, "confidence": "high",
  "reasoning": "...",
  "supporting_quotes": ["...", "...", "..."],
  "grounding": {"total_quotes": 3, "grounded": 3, "dropped": 0, "threshold": 90.0},
  "eps_surprise_pct": 25.0
}
```

`view_date = filing_date + 1 day` (the view becomes usable the next trading day).
The hybrid import (roadmap phase 3) maps this record to `InvestmentView` + `Evidence`
with `source = "research_corpus"` and `architecture_id = "one_stage"`.
