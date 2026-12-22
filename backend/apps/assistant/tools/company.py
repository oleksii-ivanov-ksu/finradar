"""Read tools about one company: its report text, price performance, results, valuation.

Everything here explains a *company*, not a weight: none of it is an input of the filing
signal or the optimiser, and the prompt tells the model to keep the two apart. Numbers in
the widgets come from the services; the model only picks the widget and comments on it.
"""

from datetime import date
from typing import Any, Literal

from pydantic import Field, field_validator

from apps.analysis.services import ViewService
from apps.assistant import blocks as bb
from apps.assistant.tools.base import (
    ToolArgs,
    ToolContext,
    ToolError,
    ToolKind,
    ToolResult,
    ToolSpec,
    pct,
    sanitize_for_model,
)
from apps.assistant.tools.read import (
    MAX_QUOTES,
    Ticker,
    _citation_items,
    _instrument,
    _remember,
    _upper,
    _view_for_model,
)
from apps.market.models import Instrument
from apps.market.services import (
    CompanyFiguresService,
    FilingTextService,
    PerformanceService,
)
from finradar_core.filings import search_passages

FILING_PASSAGES = 8
PASSAGE_CHARS = 1600
MAX_REPORTS_PER_TURN = 6
PASSAGES_KEY = "filing_passages"  # ToolContext.memo: handle → (Filing, Passage)
Period = Literal["1m", "3m", "6m", "ytd", "1y", "3y", "5y"]


def _tickers(value: Any) -> Any:
    return [_upper(v) for v in value] if isinstance(value, list) else value


# --- the text of a report -----------------------------------------------------------------


class SearchFilingArgs(ToolArgs):
    ticker: str = Ticker
    queries: list[str] = Field(
        min_length=1,
        max_length=4,
        description="2-4 short ENGLISH keyword phrasings of the question, with the synonyms a "
        "10-K/10-Q would use, e.g. ['supply constraints lead times', 'purchase commitments']",
    )
    form: Literal["10-K", "10-Q"] | None = Field(
        default=None, description="Only when the person names the annual or quarterly report"
    )
    filing_date: date | None = Field(
        default=None, description="A specific earlier report from `other_reports`"
    )
    _norm = field_validator("ticker", mode="before")(_upper)


def _passage_text(text: str) -> str:
    lines = (sanitize_for_model(line, PASSAGE_CHARS) for line in text.split("\n"))
    return "\n".join(line for line in lines if line)[:PASSAGE_CHARS]


def search_filing(ctx: ToolContext, args: SearchFilingArgs) -> ToolResult:
    instrument = _instrument(args.ticker)
    filing = FilingTextService.select(instrument, ctx.as_of_dt, args.form, args.filing_date)
    others = [
        {"form": f.form, "filing_date": f.filing_date.isoformat()}
        for f in FilingTextService.readable(instrument, ctx.as_of_dt)[:6]
        if filing is None or f.id != filing.id
    ]
    passages = FilingTextService.passages(filing) if filing else []
    if not passages:
        raise ToolError(
            "no_report_text",
            "The system has no stored text of such a report.",
            other_reports=others,
        )
    memo = ctx.memo.setdefault(PASSAGES_KEY, {})
    letters = {f.id: handle[0] for handle, (f, _) in memo.items()}
    if filing.id not in letters and len(set(letters.values())) >= MAX_REPORTS_PER_TURN:
        raise ToolError("too_many_reports", "Too many reports for one answer.")
    letter = letters.get(filing.id) or chr(ord("a") + len(set(letters.values())))
    found = search_passages(passages, args.queries, FILING_PASSAGES)
    rows = []
    for hit in found:
        handle = f"{letter}{hit.passage.index}"
        memo[handle] = (filing, hit.passage)
        row = {
            "id": handle,
            "section": sanitize_for_model(hit.passage.section, 120),
            "text": _passage_text(hit.passage.text),
        }
        if hit.passage.header:
            row["table_header"] = _passage_text(hit.passage.header)
        rows.append(row)
    return ToolResult(
        {
            "ticker": args.ticker,
            "report": filing.form,
            "filing_date": filing.filing_date.isoformat(),
            "period_end": filing.period_end.isoformat() if filing.period_end else None,
            "passages": rows,
            "other_reports": others,
            "note": "Best matching passages, not the whole report. If they do not answer the "
            "question, say it was not found in this report."
            if rows
            else "Nothing in this report matches; try other wording once, then say so.",
        }
    )


# --- share price performance --------------------------------------------------------------


class PerformanceArgs(ToolArgs):
    ticker: str = Ticker
    period: Period = Field(default="1y", description="The last year when nothing is said")
    compare_with: list[str] = Field(
        default_factory=list,
        max_length=3,
        description="Other tickers, only when the person names them; the sector and the "
        "market are always included",
    )
    _norm = field_validator("ticker", mode="before")(_upper)
    _norm_list = field_validator("compare_with", mode="before")(_tickers)


_LINE_PROBLEMS = {
    "no_history": "not enough price history for this period",
    "price_break": "the stored price history has an unexplained jump (possibly a share split), "
    "so no return is calculated",
}


def _performance(ctx: ToolContext, instruments: list[Instrument], period: str) -> ToolResult:
    result = PerformanceService.compute(instruments, period, ctx.as_of or date.today())
    if result is None:
        raise ToolError("no_prices", "No prices for this company on or before the date.")
    company, sector = result.lines[0], result.line("sector")
    difference = (
        company.return_pct - sector.return_pct
        if sector and company.return_pct is not None and sector.return_pct is not None
        else None
    )
    lines = [
        {
            "key": row.key,
            "ticker": row.ticker,
            "return_pct": pct(row.return_pct, 2),
            "problem": row.problem or None,
            "problem_date": row.problem_date.isoformat() if row.problem_date else None,
        }
        for row in result.lines
    ]
    data = {
        "ticker": company.ticker,
        "period": result.period,
        "start": result.start.isoformat(),
        "end": result.end.isoformat(),
        "sector": result.sector or None,
        "sector_companies": result.sector_companies,
        "difference_pp": pct(difference, 2),
    }
    block = bb.performance(
        {
            **data,
            "lines": [
                {**line, "points": [{"x": x.isoformat(), "y": y} for x, y in row.points]}
                for line, row in zip(lines, result.lines, strict=True)
            ],
        },
        source="get_performance",
    )
    for_model = {
        **data,
        "difference_pp": pct(difference, 1),
        "lines": [
            {
                "what": row.ticker
                or f"average of {result.sector_companies} other companies of "
                f"the sector {result.sector} in the system",
                "return_pct": pct(row.return_pct, 1),
                **({"no_data": _LINE_PROBLEMS[row.problem]} if row.problem else {}),
            }
            for row in result.lines
        ],
        "note": "Share price change in percent, dividends not included; past data, no forecast.",
    }
    return ToolResult(for_model, [block])


def get_performance(ctx: ToolContext, args: PerformanceArgs) -> ToolResult:
    others = [t for t in dict.fromkeys(args.compare_with) if t != args.ticker]
    return _performance(ctx, [_instrument(t) for t in [args.ticker, *others]], args.period)


# --- reported results ---------------------------------------------------------------------


class FundamentalsArgs(ToolArgs):
    ticker: str = Ticker
    period_type: Literal["quarter", "annual"] = "quarter"
    periods: int = Field(default=8, ge=2, le=12)
    _norm = field_validator("ticker", mode="before")(_upper)


def get_fundamentals(ctx: ToolContext, args: FundamentalsArgs) -> ToolResult:
    rows = CompanyFiguresService.reported(
        _instrument(args.ticker), ctx.as_of_dt, args.period_type, args.periods
    )
    if not rows:
        raise ToolError("no_statements", "No published statements before the as-of date.")
    data = {
        "ticker": args.ticker,
        "period_type": args.period_type,
        "currency": rows[-1].currency,
        "periods": [
            {
                "label": r.label,
                "period_end": r.period_end.isoformat(),
                "published": r.published.isoformat() if r.published else None,
                "revenue": r.revenue,
                "revenue_yoy_pct": pct(r.revenue_yoy_pct),
                "net_income": r.net_income,
                "net_income_yoy_pct": pct(r.net_income_yoy_pct),
                "operating_margin_pct": pct(r.operating_margin_pct),
                "net_margin_pct": pct(r.net_margin_pct),
                "eps": pct(r.eps, 2),
            }
            for r in rows
        ],
    }
    for_model = {
        **data,
        "periods": [
            {
                **{k: v for k, v in row.items() if k not in ("revenue", "net_income")},
                "revenue_millions": pct(r.revenue / 1e6) if r.revenue is not None else None,
                "net_income_millions": pct(r.net_income / 1e6)
                if r.net_income is not None
                else None,
            }
            for row, r in zip(data["periods"], rows, strict=True)
        ],
        "note": "Oldest first; fiscal periods. Growth is against the same period a year before; "
        "null growth means no comparable base (missing data or a loss).",
    }
    return ToolResult(for_model, [bb.fundamentals(data, source="get_fundamentals")])


# --- valuation ----------------------------------------------------------------------------


class ValuationArgs(ToolArgs):
    ticker: str = Ticker
    _norm = field_validator("ticker", mode="before")(_upper)


def get_valuation(ctx: ToolContext, args: ValuationArgs) -> ToolResult:
    instrument = _instrument(args.ticker)
    if ctx.as_of:
        raise ToolError(
            "current_only",
            "Valuation multiples exist only as a current snapshot, so they are not shown in a "
            "historical conversation.",
        )
    valuation = CompanyFiguresService.valuation(instrument)
    if valuation is None:
        raise ToolError("no_valuation", "No valuation data for this company.")
    data = {
        "ticker": args.ticker,
        "sector": valuation.sector or None,
        "as_of": valuation.as_of.date().isoformat(),
        "figures": [
            {
                "key": f.key,
                "unit": f.unit,
                "company": pct(f.company, 2),
                "sector_median": pct(f.sector_median, 2),
                "companies": f.companies,
            }
            for f in valuation.figures
        ],
    }
    note = "Last twelve months, provider data. The median is over the other companies of the "
    return ToolResult(
        {**data, "note": note + "sector in the system. Do not call a company cheap or expensive."},
        [bb.valuation(data, source="get_valuation")],
    )


# --- several companies side by side -------------------------------------------------------


class CompareCompaniesArgs(ToolArgs):
    tickers: list[str] = Field(min_length=2, max_length=4)
    _norm = field_validator("tickers", mode="before")(_tickers)

    @field_validator("tickers")
    @classmethod
    def _distinct(cls, value: list[str]) -> list[str]:
        distinct = list(dict.fromkeys(value))
        if len(distinct) < 2:
            raise ValueError("name at least two different companies")
        return distinct


def _comparison_row(ctx: ToolContext, instrument: Instrument) -> dict[str, Any]:
    performance = PerformanceService.compute([instrument], "1y", ctx.as_of or date.today())
    reported = CompanyFiguresService.reported(instrument, ctx.as_of_dt, limit=1)
    valuation = None if ctx.as_of else CompanyFiguresService.valuation(instrument)
    figures = {f.key: f.company for f in valuation.figures} if valuation else {}
    view = (
        ViewService.latest_per_instrument([instrument], as_of=ctx.as_of_dt)
        .prefetch_related("evidence")
        .first()
    )
    if view is not None:
        _remember(ctx, view)
    latest = reported[-1] if reported else None
    return {
        "ticker": instrument.ticker,
        "name": instrument.name,
        "sector": instrument.sector or None,
        "return_1y_pct": pct(performance.lines[0].return_pct) if performance else None,
        "quarter": latest.label if latest else None,
        "revenue_yoy_pct": pct(latest.revenue_yoy_pct) if latest else None,
        "net_margin_pct": pct(latest.net_margin_pct) if latest else None,
        "pe": pct(figures.get("pe")),
        "roe_pct": pct(figures.get("roe")),
        "dividend_yield_pct": pct(figures.get("dividend_yield"), 2),
        "view_id": str(view.id) if view else None,
        "view_bps": view.view_bps if view else None,
        "confidence": view.confidence if view else None,
        "filing_date": view.filing_date.isoformat() if view and view.filing_date else None,
    }


def compare_companies(ctx: ToolContext, args: CompareCompaniesArgs) -> ToolResult:
    rows = [_comparison_row(ctx, _instrument(t)) for t in args.tickers]
    data = {"as_of": (ctx.as_of or date.today()).isoformat(), "rows": rows}
    return ToolResult(
        {
            **data,
            "note": "Return: share price over one year without dividends. Revenue growth and "
            "margin: the latest reported quarter. P/E, return on equity and dividend: last "
            "twelve months. Signal: the filing view. null = no data. Do not name a winner.",
        },
        [bb.company_compare(data, source="compare_companies")],
    )


# --- one-page overview --------------------------------------------------------------------


class CompanyReportArgs(ToolArgs):
    ticker: str = Ticker
    _norm = field_validator("ticker", mode="before")(_upper)


def get_company_report(ctx: ToolContext, args: CompanyReportArgs) -> ToolResult:
    instrument = _instrument(args.ticker)
    parts = {
        "performance_1y": lambda: _performance(ctx, [instrument], "1y"),
        "results": lambda: get_fundamentals(ctx, FundamentalsArgs(ticker=args.ticker)),
        "valuation": lambda: get_valuation(ctx, ValuationArgs(ticker=args.ticker)),
    }
    payload: dict[str, Any] = {
        "ticker": args.ticker,
        "name": instrument.name,
        "sector": instrument.sector or None,
    }
    blocks: list[dict[str, Any]] = []
    for name, build in parts.items():
        try:
            part = build()
        except ToolError as exc:
            payload[name] = {"no_data": exc.message}
            continue
        payload[name] = part.for_model
        blocks.extend(part.blocks)
    view = (
        ViewService.latest_per_instrument([instrument], as_of=ctx.as_of_dt)
        .prefetch_related("evidence")
        .first()
    )
    cites: list[dict[str, Any]] = []
    if view is None:
        payload["signal"] = {"no_data": "no filing view before the as-of date"}
    else:
        _remember(ctx, view)
        payload["signal"] = {
            **_view_for_model(view),
            "reasoning": sanitize_for_model(view.reasoning, 600),
            "quotes": [
                {"position": e.position, "quote": sanitize_for_model(e.quote, 200)}
                for e in view.evidence.all()
                if e.grounded
            ][:MAX_QUOTES],
        }
        cites = _citation_items(view)
        blocks.append(bb.citations(cites))
    blocks.append(bb.link("company", ticker=args.ticker, style="link"))
    return ToolResult(payload, blocks, cites)


COMPANY_TOOLS: tuple[ToolSpec, ...] = (
    ToolSpec(
        "search_filing",
        "Search the FULL TEXT of a company's latest (or a named earlier) 10-K/10-Q and get the "
        "matching passages. Use for any question about what the report says: risks, demand, "
        "debt, plans, segments, a figure from the notes. Can be called again with other "
        "wording, for another report or another company.",
        SearchFilingArgs,
        ToolKind.READ,
        run=search_filing,
    ),
    ToolSpec(
        "get_performance",
        "How a company's share price changed over a period against the average of its sector "
        "and the market (chart and table), optionally against other named companies.",
        PerformanceArgs,
        ToolKind.READ,
        run=get_performance,
    ),
    ToolSpec(
        "get_fundamentals",
        "Reported revenue, profit, margins and earnings per share by quarter or year with "
        "growth against a year before (chart and table).",
        FundamentalsArgs,
        ToolKind.READ,
        run=get_fundamentals,
    ),
    ToolSpec(
        "get_valuation",
        "Valuation and profitability multiples (P/E, P/S, P/B, EV/EBITDA, margins, return on "
        "equity, dividend, debt) next to the sector's median.",
        ValuationArgs,
        ToolKind.READ,
        run=get_valuation,
    ),
    ToolSpec(
        "compare_companies",
        "2-4 companies side by side: one-year price change, revenue growth, margin, P/E, "
        "return on equity, dividend and the filing signal.",
        CompareCompaniesArgs,
        ToolKind.READ,
        run=compare_companies,
    ),
    ToolSpec(
        "get_company_report",
        "A complete overview of ONE company in one call: price performance, reported results, "
        "valuation, filing signal with quotes. Use when the person asks for a report, an "
        "overview or 'everything' about a company; do not add the separate tools to it.",
        CompanyReportArgs,
        ToolKind.READ,
        run=get_company_report,
    ),
)

COMPANY_PROMPT = """

COMPANIES AND THEIR REPORTS
- For a question about what a report says, search its text and answer ONLY from the passages \
returned. Right after each statement taken from a passage put a marker with the passage id and \
the exact words that support it: [[a12|words copied from passage a12]]. The \
words inside the marker are copied character by character from that passage's text, in \
English, 5 to 30 words, without "..." and without changes; the interface checks them against \
the report and shows them as quotes. Outside the markers write in the person's language and do \
not repeat the English words.
- Every bullet that states something from the report needs its own marker. If the passages do \
not answer the question, search once more with other wording; if that fails too, say that this \
report does not seem to cover it. Never fill the gap from general knowledge.
- Always name the report you read (form and filing date). Numbers in a table are in the units \
its header names; mention the unit.
- What a report says, price performance, results and valuation describe the company. They are \
NOT the reason for its signal or weight: do not connect them unless the signal's own reasoning \
says so.
- "Return" / "дохідність" / "доходность" of a company over time means its share price \
performance; if the person may have meant profit growth, add one sentence offering it.
- The widget already shows the numbers: give the conclusion in 2-3 sentences. If a line has no \
data, say why."""
