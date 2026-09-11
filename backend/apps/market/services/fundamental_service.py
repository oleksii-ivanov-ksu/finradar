"""Financial statements with explicit period / availability dates."""

import json
import logging
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from django.utils import timezone

from apps.market.models import DataSource, FundamentalRecord, Instrument, QualityStatus
from finradar_core.data import FMPClient, FMPEmptyResponseError, FMPForbiddenError

logger = logging.getLogger(__name__)

_STATEMENT_FILES = {
    FundamentalRecord.Statement.INCOME: "income_statement.json",
    FundamentalRecord.Statement.BALANCE: "balance_sheet.json",
    FundamentalRecord.Statement.CASH_FLOW: "cash_flow.json",
}
_META_KEYS = {
    "symbol",
    "cik",
    "date",
    "filingDate",
    "acceptedDate",
    "fiscalYear",
    "period",
    "reportedCurrency",
    "link",
    "finalLink",
}


def _aware(value: str | None) -> datetime | None:
    if not value:
        return None
    parsed = (
        datetime.strptime(value[:19], "%Y-%m-%d %H:%M:%S")
        if len(value) > 10
        else datetime.strptime(value[:10], "%Y-%m-%d")
    )
    return parsed.replace(tzinfo=UTC)


class FundamentalService:
    @staticmethod
    def records(
        instrument: Instrument, statement: str | None = None, period_type: str | None = None
    ):
        queryset = instrument.fundamentals.order_by("-period_end")
        if statement:
            queryset = queryset.filter(statement=statement)
        if period_type:
            queryset = queryset.filter(period_type=period_type)
        return queryset

    def upsert_rows(
        self,
        instrument: Instrument,
        statement: str,
        period_type: str,
        rows: list[dict[str, Any]],
        source: str,
    ) -> int:
        now = timezone.now()
        count = 0
        for row in rows:
            fiscal_year = row.get("fiscalYear") or row.get("calendarYear")
            if not fiscal_year or not row.get("period"):
                continue
            published_at = _aware(row.get("acceptedDate") or row.get("filingDate"))
            values = {k: v for k, v in row.items() if k not in _META_KEYS}
            FundamentalRecord.objects.update_or_create(
                instrument=instrument,
                statement=statement,
                period_type=period_type,
                fiscal_year=int(fiscal_year),
                fiscal_period=str(row["period"]),
                defaults={
                    "period_end": row.get("date"),
                    "published_at": published_at,
                    "available_at": published_at,
                    "retrieved_at": now,
                    "currency": row.get("reportedCurrency") or "USD",
                    "unit": "USD",
                    "values": values,
                    "source": source,
                    "quality_status": QualityStatus.OK if published_at else QualityStatus.SUSPECT,
                },
            )
            count += 1
        return count

    def sync_from_fmp(self, instrument: Instrument, client: FMPClient) -> tuple[bool, str]:
        fetchers = {
            FundamentalRecord.Statement.INCOME: client.income_statement,
            FundamentalRecord.Statement.BALANCE: client.balance_sheet,
            FundamentalRecord.Statement.CASH_FLOW: client.cash_flow,
        }
        total = 0
        for statement, fetch in fetchers.items():
            for period_type in ("quarter", "annual"):
                try:
                    rows = fetch(instrument.ticker, period=period_type)
                except FMPForbiddenError:
                    return False, "not covered by the FMP plan"
                except FMPEmptyResponseError:
                    continue
                total += self.upsert_rows(instrument, statement, period_type, rows, DataSource.FMP)
        logger.info("fundamentals synced", extra={"ticker": instrument.ticker, "records": total})
        return True, ""

    def import_from_research(self, instrument: Instrument, raw_dir: Path) -> int:
        """Load ``{quarterly: [...], annual: [...]}`` JSON files from the research corpus."""
        total = 0
        for statement, filename in _STATEMENT_FILES.items():
            path = raw_dir / filename
            if not path.exists():
                continue
            payload = json.loads(path.read_text(encoding="utf-8"))
            for period_type, key in (("quarter", "quarterly"), ("annual", "annual")):
                total += self.upsert_rows(
                    instrument,
                    statement,
                    period_type,
                    payload.get(key, []),
                    DataSource.RESEARCH_CORPUS,
                )
        return total
