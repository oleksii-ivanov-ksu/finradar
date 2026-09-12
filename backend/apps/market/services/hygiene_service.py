"""Universe hygiene: renamed / delisted tickers and S&P 500 membership checks.

Findings are stored on the instrument (``tags``) and logged; nothing is deleted automatically.
"""

import logging
from datetime import UTC, datetime

from apps.market.models import Instrument
from finradar_core.data import FMPClient, FMPEmptyResponseError, FMPForbiddenError

logger = logging.getLogger(__name__)


class UniverseHygieneService:
    def run(self, client: FMPClient) -> dict[str, list[str]]:
        tracked = {i.ticker: i for i in Instrument.objects.filter(is_tracked=True, is_etf=False)}
        report: dict[str, list[str]] = {"renamed": [], "delisted": [], "left_sp500": []}
        try:
            for row in client.symbol_changes(limit=500):
                old = (row.get("oldSymbol") or "").upper()
                if old in tracked:
                    report["renamed"].append(f"{old}->{row.get('newSymbol')}")
                    self._tag(tracked[old], f"renamed:{row.get('newSymbol')}:{row.get('date')}")
        except (FMPForbiddenError, FMPEmptyResponseError):
            pass
        try:
            for row in client.delisted_companies(limit=1000):
                symbol = (row.get("symbol") or "").upper()
                if symbol in tracked:
                    report["delisted"].append(symbol)
                    self._tag(tracked[symbol], f"delisted:{row.get('delistedDate')}")
        except (FMPForbiddenError, FMPEmptyResponseError):
            pass
        try:
            members = {(r.get("symbol") or "").upper() for r in client.sp500_constituents()}
            if members:
                for ticker, instrument in tracked.items():
                    if ticker not in members and "left_sp500" not in " ".join(instrument.tags):
                        report["left_sp500"].append(ticker)
                        self._tag(instrument, f"left_sp500:{datetime.now(UTC).date()}")
        except (FMPForbiddenError, FMPEmptyResponseError):
            pass
        for key, items in report.items():
            if items:
                logger.warning("universe hygiene: %s %s", key, items)
        return report

    @staticmethod
    def _tag(instrument: Instrument, tag: str) -> None:
        if tag not in instrument.tags:
            instrument.tags = [*instrument.tags, tag]
            instrument.save(update_fields=["tags", "updated_at"])
