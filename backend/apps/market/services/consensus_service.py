"""Sell-side consensus (ratings, price targets) — external context, never a signal input."""

import logging

from django.utils import timezone

from apps.market.models import AnalystConsensus, DataSource, Instrument
from finradar_core.data import FMPClient, FMPEmptyResponseError, FMPForbiddenError

logger = logging.getLogger(__name__)


def _num(value) -> float | None:
    try:
        return float(value) if value not in (None, "") else None
    except (TypeError, ValueError):
        return None


class AnalystConsensusService:
    @staticmethod
    def get(instrument: Instrument) -> AnalystConsensus | None:
        return AnalystConsensus.objects.filter(instrument=instrument).first()

    def sync_from_fmp(self, instrument: Instrument, client: FMPClient) -> tuple[bool, str]:
        def safe(call, default):
            try:
                return call()
            except (FMPForbiddenError, FMPEmptyResponseError):
                return default

        grades = safe(lambda: client.grades_consensus(instrument.ticker), {})
        targets = safe(lambda: client.price_target_consensus(instrument.ticker), {})
        summary = safe(lambda: client.price_target_summary(instrument.ticker), {})
        recent = safe(lambda: client.grades(instrument.ticker, limit=20), [])
        history = safe(lambda: client.grades_historical(instrument.ticker, limit=12), [])
        if not grades and not targets:
            return False, "no consensus data"
        AnalystConsensus.objects.update_or_create(
            instrument=instrument,
            defaults={
                "strong_buy": int(grades.get("strongBuy") or 0),
                "buy": int(grades.get("buy") or 0),
                "hold": int(grades.get("hold") or 0),
                "sell": int(grades.get("sell") or 0),
                "strong_sell": int(grades.get("strongSell") or 0),
                "consensus": str(grades.get("consensus") or ""),
                "target_high": _num(targets.get("targetHigh")),
                "target_low": _num(targets.get("targetLow")),
                "target_consensus": _num(targets.get("targetConsensus")),
                "target_median": _num(targets.get("targetMedian")),
                "target_last_quarter_avg": _num(summary.get("lastQuarterAvgPriceTarget")),
                "target_last_quarter_count": summary.get("lastQuarterCount"),
                "target_last_year_avg": _num(summary.get("lastYearAvgPriceTarget")),
                "target_last_year_count": summary.get("lastYearCount"),
                "recent_grades": [
                    {
                        "date": r.get("date"),
                        "firm": r.get("gradingCompany"),
                        "previous": r.get("previousGrade"),
                        "new": r.get("newGrade"),
                        "action": (r.get("action") or "").lower(),
                    }
                    for r in sorted(recent, key=lambda r: r.get("date") or "", reverse=True)[:30]
                    if r.get("date")
                ],
                "rating_history": sorted(
                    (
                        {
                            "date": r.get("date"),
                            "strong_buy": int(r.get("analystRatingsStrongBuy") or 0),
                            "buy": int(r.get("analystRatingsBuy") or 0),
                            "hold": int(r.get("analystRatingsHold") or 0),
                            "sell": int(r.get("analystRatingsSell") or 0),
                            "strong_sell": int(r.get("analystRatingsStrongSell") or 0),
                        }
                        for r in history
                        if r.get("date")
                    ),
                    key=lambda r: r["date"],
                ),
                "source": DataSource.FMP,
                "retrieved_at": timezone.now(),
            },
        )
        logger.info("consensus synced", extra={"ticker": instrument.ticker})
        return True, ""
