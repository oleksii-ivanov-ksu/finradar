"""Reported results and valuation of one company, ready for a table or a chart.

Display context only (see ``docs/ROADMAP_FMP.md``): never an input of signals or weights.
Missing figures stay ``None``.
"""

from dataclasses import dataclass
from datetime import date, datetime
from statistics import median
from typing import Any

from apps.market.models import FundamentalRecord, Instrument, MetricsSnapshot
from apps.market.services.company_data_service import KEY_FIGURES

# key → True when the provider stores it as a fraction and people read it in percent
VALUATION_FIGURES = {
    "pe": False,
    "ps": False,
    "pb": False,
    "ev_to_ebitda": False,
    "net_margin": True,
    "roe": True,
    "dividend_yield": True,
    "debt_to_equity": False,
}
_MEANINGLESS_BELOW_ZERO = frozenset({"pe", "pb", "ev_to_ebitda", "debt_to_equity"})


@dataclass(frozen=True, slots=True)
class ReportedPeriod:
    label: str  # "Q2 2027" | "FY 2026" (fiscal)
    period_end: date
    published: date | None
    currency: str
    revenue: float | None
    revenue_yoy_pct: float | None
    net_income: float | None
    net_income_yoy_pct: float | None
    operating_margin_pct: float | None
    net_margin_pct: float | None
    eps: float | None


@dataclass(frozen=True, slots=True)
class ValuationFigure:
    key: str
    unit: str  # "x" | "pct"
    company: float | None
    sector_median: float | None
    companies: int  # how many other companies the median is taken over


@dataclass(frozen=True, slots=True)
class Valuation:
    as_of: datetime
    sector: str
    figures: list[ValuationFigure]


def _number(values: dict[str, Any], key: str) -> float | None:
    value = values.get(key)
    return float(value) if isinstance(value, int | float) else None


def _share(part: float | None, whole: float | None) -> float | None:
    return part / whole * 100 if part is not None and whole and whole > 0 else None


def _growth(now: float | None, before: float | None) -> float | None:
    """Percent change; undefined when the base is a loss or zero."""
    return (now / before - 1) * 100 if now is not None and before and before > 0 else None


class CompanyFiguresService:
    @staticmethod
    def reported(
        instrument: Instrument, as_of: datetime, period_type: str = "quarter", limit: int = 8
    ) -> list[ReportedPeriod]:
        """Latest ``limit`` income statements known before ``as_of``, oldest first."""
        per_year = 4 if period_type == "quarter" else 1
        records = list(
            instrument.fundamentals.filter(
                statement=FundamentalRecord.Statement.INCOME,
                period_type=period_type,
                available_at__lt=as_of,
            ).order_by("-period_end")[: limit + per_year + 1]
        )
        by_period = {(r.fiscal_year, r.fiscal_period): r.values for r in records}
        rows = []
        for record in records[:limit]:
            now = record.values
            before = by_period.get((record.fiscal_year - 1, record.fiscal_period), {})
            revenue, income = _number(now, "revenue"), _number(now, "netIncome")
            eps = _number(now, "epsDiluted")
            rows.append(
                ReportedPeriod(
                    label=f"{record.fiscal_period} {record.fiscal_year}",
                    period_end=record.period_end,
                    published=record.published_at.date() if record.published_at else None,
                    currency=record.currency,
                    revenue=revenue,
                    revenue_yoy_pct=_growth(revenue, _number(before, "revenue")),
                    net_income=income,
                    net_income_yoy_pct=_growth(income, _number(before, "netIncome")),
                    operating_margin_pct=_share(_number(now, "operatingIncome"), revenue),
                    net_margin_pct=_share(income, revenue),
                    eps=eps if eps is not None else _number(now, "eps"),
                )
            )
        return rows[::-1]

    @staticmethod
    def _figures(snapshot: MetricsSnapshot) -> dict[str, float | None]:
        merged = {**snapshot.key_metrics_ttm, **snapshot.ratios_ttm}
        source = {ours: theirs for theirs, ours in KEY_FIGURES.items()}
        figures: dict[str, float | None] = {}
        for key, is_fraction in VALUATION_FIGURES.items():
            value = _number(merged, source[key])
            if value is not None and value < 0 and key in _MEANINGLESS_BELOW_ZERO:
                value = None
            figures[key] = value * 100 if value is not None and is_fraction else value
        return figures

    @classmethod
    def valuation(cls, instrument: Instrument) -> Valuation | None:
        """Latest provider snapshot next to the median of the sector's other companies."""
        snapshot = MetricsSnapshot.objects.filter(instrument=instrument).first()
        if snapshot is None:
            return None
        peers = (
            MetricsSnapshot.objects.filter(
                instrument__is_tracked=True, instrument__sector=instrument.sector
            ).exclude(instrument=instrument)
            if instrument.sector
            else []
        )
        own, others = cls._figures(snapshot), [cls._figures(p) for p in peers]
        figures = []
        for key, is_fraction in VALUATION_FIGURES.items():
            known = [f[key] for f in others if f[key] is not None]
            figures.append(
                ValuationFigure(
                    key=key,
                    unit="pct" if is_fraction else "x",
                    company=own[key],
                    sector_median=median(known) if known else None,
                    companies=len(known),
                )
            )
        return Valuation(snapshot.retrieved_at, instrument.sector, figures)
