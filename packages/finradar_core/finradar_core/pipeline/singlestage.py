"""One-stage view generator (phase 1).

Contract (mirrors ``SingleStageView`` in the research code, schema is frozen):

.. code-block:: json

    {
      "view_bps": -300..300,
      "confidence": "high" | "medium" | "low",
      "reasoning": "2-3 sentences naming the drivers",
      "supporting_quotes": ["<=160 chars verbatim", "..."]
    }

``SingleStageGenerator(api_key, model, base_url, temperature=0.3, max_tokens=1500,
grounding_threshold=90.0, max_input_tokens=80_000)``
    ``.generate(ticker, filing_text, filing_type, filing_date, quant: QuantContext)
    -> tuple[SingleStageView, GroundingSummary]``

``QuantContext`` carries only point-in-time-safe numbers: EPS/revenue surprise, analyst
dispersion, 1M/3M return, 60-day volatility, sector, view_date. No user data ever enters
the prompt (see CLAUDE.md, LLM boundary).
"""
