"""Full text of a stored filing as passages: point-in-time selection, search, reading.

Used when a person asks about a report. The result never enters the signal pipeline.
Positions of passages are stable for one ``version`` (splitting rules + document hash);
a saved quote carries the version it was located in.
"""

import dataclasses
from datetime import date, datetime

from apps.market.models import Filing, Instrument
from apps.market.services.filing_service import FilingService
from core.cache import cached
from finradar_core.filings import PASSAGES_VERSION, Passage, split_passages

PASSAGES_TTL = 6 * 3600


class FilingTextService:
    @staticmethod
    def readable(instrument: Instrument, as_of: datetime):
        """Filings with a stored document the system could have seen before ``as_of``."""
        return FilingService.available_before(instrument, as_of).exclude(storage_key="")

    @classmethod
    def select(
        cls,
        instrument: Instrument,
        as_of: datetime,
        form: str | None = None,
        filing_date: date | None = None,
    ) -> Filing | None:
        queryset = cls.readable(instrument, as_of)
        if form:
            queryset = queryset.filter(form=form)
        if filing_date:
            queryset = queryset.filter(filing_date=filing_date)
        return queryset.first()

    @staticmethod
    def version(filing: Filing) -> str:
        return f"{PASSAGES_VERSION}:{filing.content_hash[:12]}"

    @classmethod
    def passages(cls, filing: Filing) -> list[Passage]:
        """All passages of the document; empty when it is not in storage."""

        def produce() -> list[dict]:
            html = FilingService.load_html(filing)
            return [dataclasses.asdict(p) for p in split_passages(html)] if html else []

        key = f"filing-passages:{filing.id}:{cls.version(filing)}"
        return [Passage(**row) for row in cached(key, PASSAGES_TTL, produce)]
