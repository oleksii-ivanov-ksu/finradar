"""Point-in-time quantitative context for a filing (ported from the research InputBuilder).

Everything is computed from data available on the filing date:
- earnings surprise from the latest reported quarter published *before* the view date,
  matched to the consensus estimate for the same period end (±5 days);
- an |EPS surprise| above 200 % is treated as a GAAP/adjusted mismatch and nullified;
- 1M / 3M returns and annualised 60-day volatility from daily closes up to the filing date.
"""

import math
from datetime import date, datetime, timedelta

from apps.market.models import Filing, FundamentalRecord, Instrument
from apps.market.services import EstimateService
from finradar_core.pipeline import QuantContext

EXTREME_SURPRISE_PCT = 200.0
MIN_PRICE_HISTORY = 63


class QuantContextBuilder:
    def build(self, filing: Filing) -> QuantContext:
        instrument = filing.instrument
        view_date = filing.filing_date + timedelta(days=1)
        surprise = self._earnings_surprise(instrument, view_date)
        ret_1m, ret_3m, vol_60d = self._price_metrics(instrument, filing.filing_date)
        return QuantContext(
            sector=instrument.sector or None,
            view_date=view_date.isoformat(),
            eps_surprise_pct=surprise.get("eps_surprise_pct"),
            revenue_surprise_pct=surprise.get("revenue_surprise_pct"),
            dispersion=surprise.get("dispersion"),
            price_return_1m=ret_1m,
            price_return_3m=ret_3m,
            price_volatility_60d=vol_60d,
        )

    @staticmethod
    def _earnings_surprise(instrument: Instrument, view_date: date) -> dict[str, float | None]:
        cutoff = datetime.combine(
            view_date, datetime.min.time(), tzinfo=datetime.now().astimezone().tzinfo
        )
        quarters = (
            instrument.fundamentals.filter(
                statement=FundamentalRecord.Statement.INCOME,
                period_type="quarter",
                published_at__lt=cutoff,
            )
            .exclude(period_end__isnull=True)
            .order_by("-published_at")
        )
        for record in quarters[:8]:
            estimate = EstimateService.match_for_period(instrument, record.period_end)
            if estimate is None or not estimate.eps_avg:
                continue
            values = record.values
            eps_actual = values.get("epsDiluted") or values.get("eps")
            revenue_actual = values.get("revenue")
            eps_surprise = _pct(eps_actual, estimate.eps_avg)
            revenue_surprise = _pct(revenue_actual, estimate.revenue_avg)
            if eps_surprise is not None and abs(eps_surprise) > EXTREME_SURPRISE_PCT:
                return {}
            dispersion = None
            if estimate.eps_high is not None and estimate.eps_low is not None:
                dispersion = round(
                    (estimate.eps_high - estimate.eps_low) / abs(estimate.eps_avg), 4
                )
            return {
                "eps_surprise_pct": _round(eps_surprise),
                "revenue_surprise_pct": _round(revenue_surprise),
                "dispersion": dispersion,
            }
        return {}

    @staticmethod
    def _price_metrics(
        instrument: Instrument, as_of: date
    ) -> tuple[float | None, float | None, float | None]:
        closes = [
            float(c)
            for c in instrument.prices.filter(date__lte=as_of)
            .order_by("-date")
            .values_list("close", flat=True)[:64]
        ]
        closes.reverse()
        if len(closes) < MIN_PRICE_HISTORY:
            return None, None, None
        current = closes[-1]
        ret_1m = _round((current - closes[-22]) / closes[-22] * 100) if len(closes) >= 22 else None
        ret_3m = _round((current - closes[-64]) / closes[-64] * 100) if len(closes) >= 64 else None
        returns = [(b - a) / a for a, b in zip(closes[-61:-1], closes[-60:], strict=True)]
        mean = sum(returns) / len(returns)
        std = math.sqrt(sum((r - mean) ** 2 for r in returns) / (len(returns) - 1))
        return ret_1m, ret_3m, _round(std * math.sqrt(252) * 100)


def _pct(actual, estimate) -> float | None:
    if actual is None or not estimate:
        return None
    return (float(actual) - float(estimate)) / abs(float(estimate)) * 100


def _round(value: float | None, digits: int = 2) -> float | None:
    return None if value is None else round(value, digits)
