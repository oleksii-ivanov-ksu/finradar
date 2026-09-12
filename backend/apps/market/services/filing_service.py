"""SEC filings: discovery (FMP list), download to object storage, section parsing,
and import of the research corpus. The HTML is the primary source for quotes, so the
stored document is hashed and the parser version recorded for reproducibility.
"""

import hashlib
import json
import logging
import re
from datetime import UTC, date, datetime
from pathlib import Path
from typing import Any

from django.core.files.base import ContentFile
from django.core.files.storage import default_storage
from django.utils import timezone

from apps.market.models import DataSource, Filing, Instrument
from finradar_core.data import FMPClient, FMPEmptyResponseError, FMPForbiddenError
from finradar_core.filings import SECFilingParser

logger = logging.getLogger(__name__)

PARSER_VERSION = "sec_parser_v1"
FORM_TYPES = ("10-K", "10-Q")
_ACCESSION_RE = re.compile(r"(\d{10}-\d{2}-\d{6})")


def _aware(value: str | None) -> datetime | None:
    if not value:
        return None
    fmt = "%Y-%m-%d %H:%M:%S" if len(value) > 10 else "%Y-%m-%d"
    return datetime.strptime(value[:19], fmt).replace(tzinfo=UTC)


def storage_key_for(instrument: Instrument, form: str, filing_date: date) -> str:
    return f"filings/{instrument.ticker}/{form}_{filing_date.isoformat()}.html"


class FilingService:
    @staticmethod
    def get(filing_id) -> Filing | None:
        return Filing.objects.select_related("instrument").filter(id=filing_id).first()

    @staticmethod
    def for_instrument(instrument: Instrument):
        return instrument.filings.order_by("-filing_date")

    @staticmethod
    def available_before(instrument: Instrument, as_of: datetime):
        """Point-in-time: filings the system could have seen strictly before ``as_of``."""
        return instrument.filings.filter(
            available_at__lt=as_of, status=Filing.Status.PARSED
        ).order_by("-filing_date")

    # --- discovery -----------------------------------------------------------

    def discover_from_fmp(
        self,
        instrument: Instrument,
        client: FMPClient,
        start: str | None = None,
        *,
        available_from: datetime | None = None,
    ) -> tuple[list[Filing], str]:
        """Register filings FMP lists since ``start``.

        ``available_from`` marks a backfill: the system could not have seen those
        documents before that moment, so ``available_at`` is never earlier than it.
        """
        try:
            rows = client.sec_filings(instrument.ticker, start=start, form_types=FORM_TYPES)
        except FMPForbiddenError:
            return [], "not covered by the FMP plan"
        except FMPEmptyResponseError:
            return [], ""
        created = self.register_rows(
            instrument, rows, DataSource.FMP, available_from=available_from
        )
        return created, ""

    def register_rows(
        self,
        instrument: Instrument,
        rows: list[dict[str, Any]],
        source: str,
        *,
        available_from: datetime | None = None,
    ) -> list[Filing]:
        """Create ``Filing`` rows (status *discovered*) for rows not seen before."""
        created: list[Filing] = []
        for row in rows:
            form = row.get("formType")
            if form not in FORM_TYPES or not row.get("finalLink"):
                continue
            filing_date = _aware(row["filingDate"]).date()
            accepted = _aware(row.get("acceptedDate")) or _aware(row["filingDate"])
            available = max(accepted, available_from) if available_from else accepted
            match = _ACCESSION_RE.search(row.get("link") or row["finalLink"])
            filing, was_created = Filing.objects.get_or_create(
                instrument=instrument,
                form=form,
                filing_date=filing_date,
                defaults={
                    "accession": match.group(1) if match else "",
                    "cik": (row.get("cik") or instrument.cik or "").zfill(10),
                    "index_url": row.get("link") or "",
                    "document_url": row["finalLink"],
                    "published_at": accepted,
                    "available_at": available,
                    "retrieved_at": timezone.now(),
                    "source": source,
                    "backfilled_at": available_from,
                },
            )
            if was_created:
                created.append(filing)
        return created

    # --- download / parse ------------------------------------------------------

    def download(self, filing: Filing, client: FMPClient) -> tuple[bool, str]:
        """Fetch the document from EDGAR, store it, hash it and parse its sections."""
        try:
            html = client.fetch_filing_html(filing.document_url)
        except Exception as exc:  # noqa: BLE001 - recorded on the row, task decides on retry
            return self._fail(filing, f"download failed: {type(exc).__name__}")
        return self.store_html(filing, html)

    def store_html(self, filing: Filing, html: str) -> tuple[bool, str]:
        key = storage_key_for(filing.instrument, filing.form, filing.filing_date)
        if default_storage.exists(key):
            default_storage.delete(key)
        default_storage.save(key, ContentFile(html.encode("utf-8")))
        filing.storage_key = key
        filing.content_hash = hashlib.sha256(html.encode("utf-8")).hexdigest()
        filing.content_length = len(html)
        filing.status = Filing.Status.DOWNLOADED
        filing.error = ""
        filing.save()
        return self.parse(filing, html)

    def parse(self, filing: Filing, html: str | None = None) -> tuple[bool, str]:
        html = html if html is not None else self.load_html(filing)
        if html is None:
            return self._fail(filing, "document not in storage")
        sections = SECFilingParser(html, filename=str(filing)).extract_all_sections()
        filing.sections_found = sorted(sections)
        filing.parser_version = PARSER_VERSION
        if not sections:
            return self._fail(filing, "no sections found")
        filing.status = Filing.Status.PARSED
        filing.error = ""
        filing.save()
        return True, ""

    @staticmethod
    def load_html(filing: Filing) -> str | None:
        if not filing.storage_key or not default_storage.exists(filing.storage_key):
            return None
        with default_storage.open(filing.storage_key, "rb") as handle:
            return handle.read().decode("utf-8", errors="ignore")

    def load_sections(self, filing: Filing) -> dict[str, str]:
        html = self.load_html(filing)
        if html is None:
            return {}
        return SECFilingParser(html, filename=str(filing)).extract_all_sections()

    @staticmethod
    def _fail(filing: Filing, message: str) -> tuple[bool, str]:
        filing.status = Filing.Status.FAILED
        filing.error = message[:500]
        filing.save(
            update_fields=["status", "error", "sections_found", "parser_version", "updated_at"]
        )
        logger.warning("filing %s: %s", filing, message)
        return False, message

    # --- research corpus -----------------------------------------------------------

    def import_from_research(
        self,
        instrument: Instrument,
        raw_dir: Path,
        *,
        with_html: bool = True,
        refresh_existing: bool = False,
    ) -> int:
        """Register the corpus filings (``filings.json`` + ``filings/<form>_<date>.html``).

        With ``refresh_existing`` the HTML of already-known corpus filings is re-stored
        when the file on disk differs from what is in storage (by SHA-256).
        """
        manifest = raw_dir / "filings.json"
        if not manifest.exists():
            return 0
        rows = json.loads(manifest.read_text(encoding="utf-8"))
        created = self.register_rows(instrument, rows, DataSource.RESEARCH_CORPUS)
        if not with_html:
            return len(created)
        targets = list(created)
        if refresh_existing:
            known = {f.id for f in created}
            corpus = instrument.filings.filter(source=DataSource.RESEARCH_CORPUS)
            targets += [f for f in corpus if f.id not in known]
        for filing in targets:
            path = raw_dir / "filings" / f"{filing.form}_{filing.filing_date.isoformat()}.html"
            if not path.exists():
                continue
            html = path.read_text(encoding="utf-8", errors="ignore")
            if self._stored_differs(filing, html):
                self.store_html(filing, html)
        return len(created)

    @staticmethod
    def _stored_differs(filing: Filing, html: str) -> bool:
        """True when the DB hash or the object in storage does not match ``html``."""
        payload = html.encode("utf-8")
        if filing.content_hash != hashlib.sha256(payload).hexdigest():
            return True
        key = filing.storage_key or ""
        return not default_storage.exists(key) or default_storage.size(key) != len(payload)
