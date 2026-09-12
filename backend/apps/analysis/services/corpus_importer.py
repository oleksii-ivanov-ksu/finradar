"""Import ready one-stage views from the research corpus (hybrid mode).

Each ``views_singlestage/<TICKER>/view_<date>_<period>.json`` becomes an
``InvestmentView`` with ``source=research_corpus``. Quotes are re-grounded against the
stored filing text when it is available; otherwise they are kept as *unverified* so
the UI can say so.
"""

import json
import logging
from datetime import UTC, datetime, timedelta
from pathlib import Path

from django.db import transaction
from django.utils import timezone

from apps.analysis.models import Evidence, InvestmentView
from apps.market.models import DataSource, Filing, Instrument
from apps.market.services import FilingService
from core.cache import bump
from finradar_core.filings import GroundingValidator
from finradar_core.pipeline import ARCHITECTURE_ID

logger = logging.getLogger(__name__)


class CorpusViewImporter:
    def __init__(self, views_root: Path) -> None:
        self.views_root = views_root

    def import_instrument(self, instrument: Instrument, *, reground: bool = True) -> int:
        folder = self.views_root / instrument.ticker
        if not folder.exists():
            return 0
        count = 0
        for path in sorted(folder.glob("view_*.json")):
            payload = json.loads(path.read_text(encoding="utf-8"))
            if self._import_one(instrument, payload, reground=reground):
                count += 1
        if count:
            bump("signals")
        return count

    @transaction.atomic
    def _import_one(self, instrument: Instrument, payload: dict, *, reground: bool) -> bool:
        filing_date = datetime.strptime(payload["filing_date"], "%Y-%m-%d").date()
        filing = Filing.objects.filter(
            instrument=instrument, form=payload["filing_type"], filing_date=filing_date
        ).first()
        lookup = {
            "instrument": instrument,
            "filing_type": payload["filing_type"],
            "filing_date": filing_date,
            "architecture_id": ARCHITECTURE_ID,
            "source": DataSource.RESEARCH_CORPUS,
        }
        if InvestmentView.objects.filter(**lookup).exists():
            return False
        available_at = (
            filing.available_at
            if filing and filing.available_at
            else datetime.combine(filing_date, datetime.min.time(), tzinfo=UTC)
        )
        view = InvestmentView.objects.create(
            **lookup,
            filing=filing,
            run=None,
            fiscal_period=payload.get("fiscal_period", ""),
            view_date=datetime.strptime(payload["view_date"], "%Y-%m-%d").date()
            if payload.get("view_date")
            else filing_date + timedelta(days=1),
            view_bps=int(payload["view_bps"]),
            confidence=payload["confidence"],
            reasoning=payload.get("reasoning", ""),
            quant={"eps_surprise_pct": payload.get("eps_surprise_pct")},
            grounding=payload.get("grounding", {}),
            model="research_corpus",
            published_at=available_at,
            available_at=available_at,
            retrieved_at=timezone.now(),
        )
        self._store_evidence(
            view,
            payload.get("supporting_quotes", []),
            filing if reground else None,
            corpus_grounding=payload.get("grounding") or {},
        )
        return True

    @staticmethod
    def _store_evidence(
        view: InvestmentView,
        quotes: list[str],
        filing: Filing | None,
        corpus_grounding: dict | None = None,
    ) -> None:
        validator = None
        corpus_grounding = corpus_grounding or {}
        # The research pipeline already dropped ungrounded quotes: when it reports every
        # remaining quote as grounded we keep that verdict instead of "unverified".
        corpus_verified = bool(quotes) and corpus_grounding.get("grounded") == len(quotes)
        if filing is not None and filing.status == Filing.Status.PARSED:
            sections = FilingService().load_sections(filing)
            if sections:
                validator = GroundingValidator()
                validator.set_document("\n\n".join(sections.values()))
        rows = []
        for i, quote in enumerate(quotes):
            if validator is None:
                rows.append(
                    Evidence(
                        view=view,
                        position=i,
                        quote=quote,
                        grounded=corpus_verified,
                        score=float(corpus_grounding.get("threshold") or 0.0)
                        if corpus_verified
                        else 0.0,
                        method=Evidence.Method.CORPUS
                        if corpus_verified
                        else Evidence.Method.UNVERIFIED,
                    )
                )
            else:
                result = validator.check_quote(quote)
                rows.append(
                    Evidence(
                        view=view,
                        position=i,
                        quote=quote,
                        grounded=result.grounded,
                        score=result.score,
                        method=result.method,
                    )
                )
        Evidence.objects.bulk_create(rows)
        if validator is not None:
            grounded = sum(1 for r in rows if r.grounded)
            view.grounding = {
                "total_quotes": len(rows),
                "grounded": grounded,
                "dropped": len(rows) - grounded,
                "threshold": validator.threshold,
                "regrounded": True,
            }
            view.save(update_fields=["grounding", "updated_at"])
