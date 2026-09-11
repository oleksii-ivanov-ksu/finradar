"""Generate, store and query one-stage views."""

import hashlib
import logging
from dataclasses import asdict
from datetime import datetime, timedelta

from django.db import transaction
from django.db.models import OuterRef, QuerySet, Subquery
from django.utils import timezone

from apps.analysis.models import Evidence, InvestmentView, MethodRun
from apps.analysis.services.generator_factory import METHOD_VERSION
from apps.analysis.services.quant_context import QuantContextBuilder
from apps.market.models import DataSource, Filing, Instrument
from apps.market.services import FilingService
from core.cache import bump
from finradar_core.pipeline import (
    ARCHITECTURE_ID,
    GenerationResult,
    LLMTruncatedError,
    SingleStageGenerator,
)
from finradar_core.pipeline.singlestage import SYSTEM_PROMPT, USER_PROMPT

logger = logging.getLogger(__name__)

PROMPT_HASH = hashlib.sha256((SYSTEM_PROMPT + USER_PROMPT).encode()).hexdigest()[:16]


class ViewService:
    # --- queries ---------------------------------------------------------------

    @staticmethod
    def get(view_id) -> InvestmentView | None:
        return (
            InvestmentView.objects.select_related("instrument", "filing", "run")
            .prefetch_related("evidence")
            .filter(id=view_id)
            .first()
        )

    @staticmethod
    def timeline(instrument: Instrument, as_of: datetime | None = None) -> QuerySet[InvestmentView]:
        queryset = instrument.views.select_related("filing").prefetch_related("evidence")
        if as_of is not None:
            queryset = queryset.filter(available_at__lt=as_of)
        return queryset.order_by("-view_date")

    @staticmethod
    def latest_per_instrument(
        instruments: QuerySet[Instrument] | list[Instrument], as_of: datetime | None = None
    ) -> QuerySet[InvestmentView]:
        """One view per instrument: the most recent one available before ``as_of``."""
        candidates = InvestmentView.objects.filter(instrument=OuterRef("instrument"))
        if as_of is not None:
            candidates = candidates.filter(available_at__lt=as_of)
        latest_ids = candidates.order_by("-view_date", "-created_at").values("id")[:1]
        queryset = InvestmentView.objects.filter(instrument__in=instruments)
        if as_of is not None:
            queryset = queryset.filter(available_at__lt=as_of)
        return queryset.filter(id=Subquery(latest_ids)).select_related("instrument", "filing")

    @staticmethod
    def existing_for(filing: Filing, source: str = DataSource.FMP) -> InvestmentView | None:
        return InvestmentView.objects.filter(
            instrument=filing.instrument,
            filing_type=filing.form,
            filing_date=filing.filing_date,
            architecture_id=ARCHITECTURE_ID,
            source=source,
        ).first()

    # --- generation --------------------------------------------------------------

    def generate_for_filing(
        self, filing: Filing, generator: SingleStageGenerator, *, force: bool = False
    ) -> tuple[InvestmentView | None, str]:
        """Run the one-stage pipeline on a parsed filing and persist view + evidence + run."""
        if filing.status != Filing.Status.PARSED:
            return None, f"filing not parsed ({filing.status})"
        existing = self.existing_for(filing)
        if existing is not None and not force:
            return existing, "exists"

        run = MethodRun.objects.create(
            filing=filing,
            method_version=METHOD_VERSION,
            architecture_id=ARCHITECTURE_ID,
            model=generator.model,
            prompt_version="one_stage_v1",
            prompt_hash=PROMPT_HASH,
            config={
                "temperature": generator.temperature,
                "max_tokens": generator.max_tokens,
                "max_input_tokens": generator.max_input_tokens,
                "grounding_threshold": generator.grounding_threshold,
            },
            status=MethodRun.Status.RUNNING,
            started_at=timezone.now(),
            source=DataSource.FMP,
        )
        sections = FilingService().load_sections(filing)
        quant = QuantContextBuilder().build(filing)
        try:
            result = generator.generate(
                filing.instrument.ticker,
                sections,
                filing.form,
                filing.filing_date.isoformat(),
                quant,
            )
        except LLMTruncatedError as exc:
            return None, self._fail(run, f"truncated: {exc}")
        except Exception as exc:  # noqa: BLE001 - recorded on the run; the task decides about retries
            return None, self._fail(run, f"{type(exc).__name__}: {exc}")
        if result is None:
            return None, self._fail(run, "no usable sections")

        view = self._store(filing, run, result, quant, replace=existing if force else None)
        bump("signals")
        run.status = MethodRun.Status.READY
        run.finished_at = timezone.now()
        run.input_tokens, run.output_tokens = result.input_tokens, result.output_tokens
        run.save()
        logger.info(
            "view generated",
            extra={
                "ticker": filing.instrument.ticker,
                "filing": str(filing),
                "view_bps": view.view_bps,
                "confidence": view.confidence,
            },
        )
        return view, ""

    @transaction.atomic
    def _store(
        self,
        filing: Filing,
        run: MethodRun,
        result: GenerationResult,
        quant,
        *,
        replace: InvestmentView | None,
    ) -> InvestmentView:
        if replace is not None:
            replace.delete()
        view = InvestmentView.objects.create(
            instrument=filing.instrument,
            filing=filing,
            run=run,
            architecture_id=result.architecture_id,
            source=DataSource.FMP,
            filing_type=filing.form,
            filing_date=filing.filing_date,
            view_date=filing.filing_date + timedelta(days=1),
            view_bps=result.view.view_bps,
            confidence=result.view.confidence,
            reasoning=result.view.reasoning,
            quant=asdict(quant),
            grounding=result.grounding.as_dict(),
            model=result.model,
            published_at=timezone.now(),
            available_at=filing.available_at,
            retrieved_at=timezone.now(),
            period_end=filing.period_end,
        )
        Evidence.objects.bulk_create(
            Evidence(
                view=view,
                position=i,
                quote=quote,
                grounded=res.grounded,
                score=res.score,
                method=res.method,
            )
            for i, (quote, res) in enumerate(
                zip(result.raw_quotes, result.grounding_results, strict=True)
            )
        )
        return view

    @staticmethod
    def _fail(run: MethodRun, message: str) -> str:
        run.status = MethodRun.Status.FAILED
        run.error = message[:1000]
        run.finished_at = timezone.now()
        run.save(update_fields=["status", "error", "finished_at", "updated_at"])
        logger.warning("view generation failed for run %s: %s", run.id, message)
        return message
