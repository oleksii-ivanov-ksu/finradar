"""Analyst consensus estimates (context for the quant block of the pipeline)."""

import json
import logging
from datetime import date, datetime
from pathlib import Path
from typing import Any

from django.utils import timezone

from apps.market.models import AnalystEstimate, DataSource, Instrument
from finradar_core.data import FMPClient, FMPEmptyResponseError, FMPForbiddenError

logger = logging.getLogger(__name__)

_FIELDS = {
    "eps_avg": "epsAvg",
    "eps_high": "epsHigh",
    "eps_low": "epsLow",
    "revenue_avg": "revenueAvg",
    "revenue_high": "revenueHigh",
    "revenue_low": "revenueLow",
    "num_analysts_eps": "numAnalystsEps",
    "num_analysts_revenue": "numAnalystsRevenue",
}


class EstimateService:
    @staticmethod
    def match_for_period(
        instrument: Instrument, period_end: date, tolerance_days: int = 5
    ) -> AnalystEstimate | None:
        """Estimate whose period end is within ``tolerance_days`` of the reported period end."""
        window = (period_end.toordinal() - tolerance_days, period_end.toordinal() + tolerance_days)
        candidates = instrument.estimates.filter(
            period_type="quarter",
            period_end__gte=date.fromordinal(window[0]),
            period_end__lte=date.fromordinal(window[1]),
        )
        return min(candidates, key=lambda e: abs((e.period_end - period_end).days), default=None)

    def upsert_rows(
        self, instrument: Instrument, rows: list[dict[str, Any]], period_type: str, source: str
    ) -> int:
        now = timezone.now()
        count = 0
        for row in rows:
            if not row.get("date"):
                continue
            defaults = {field: row.get(key) for field, key in _FIELDS.items()}
            defaults.update({"source": source, "retrieved_at": now})
            AnalystEstimate.objects.update_or_create(
                instrument=instrument,
                period_end=datetime.strptime(row["date"][:10], "%Y-%m-%d").date(),
                period_type=period_type,
                defaults=defaults,
            )
            count += 1
        return count

    def sync_from_fmp(self, instrument: Instrument, client: FMPClient) -> tuple[bool, str]:
        try:
            rows = client.analyst_estimates(instrument.ticker, period="quarter")
        except FMPForbiddenError:
            return False, "not covered by the FMP plan"
        except FMPEmptyResponseError:
            return False, "no estimates"
        count = self.upsert_rows(instrument, rows, "quarter", DataSource.FMP)
        logger.info("estimates synced", extra={"ticker": instrument.ticker, "records": count})
        return True, ""

    def import_from_research(self, instrument: Instrument, raw_dir: Path) -> int:
        path = raw_dir / "analyst_estimates.json"
        if not path.exists():
            return 0
        rows = json.loads(path.read_text(encoding="utf-8"))
        return self.upsert_rows(instrument, rows, "quarter", DataSource.RESEARCH_CORPUS)
