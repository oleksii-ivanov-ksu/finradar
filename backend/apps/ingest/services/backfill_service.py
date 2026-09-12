"""Plan and execute a backfill run step by step.

Point-in-time rule: everything a backfill brings in was *not* visible to the system during
the pause, so filings (and the views generated from them) get ``available_at`` = the moment
the run started, never the original acceptance date. Prices and fundamentals are stamped
``retrieved_at`` by their services as usual.

Each step calls the same market/analysis services the scheduled syncs use; the tasks in
``apps.ingest.tasks`` only decide about retries and bookkeeping.
"""

import logging
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import date, timedelta
from typing import Any

from django.db import transaction
from django.db.models import F, Q
from django.utils import timezone

from apps.analysis.services import ViewService, get_generator
from apps.ingest.models import (
    MARKET_WIDE_PARTS,
    PER_INSTRUMENT_PARTS,
    BackfillPart,
    BackfillRun,
    BackfillStep,
)
from apps.market.models import Filing, Instrument, QualityStatus
from apps.market.services import (
    AnalystConsensusService,
    CalendarService,
    CompanyDataService,
    EstimateService,
    FilingService,
    FundamentalService,
    InstrumentService,
    MacroService,
    PriceService,
    get_fmp_client,
)
from core.cache import bump
from finradar_core.data import FMPClient

logger = logging.getLogger(__name__)

PRICE_OVERLAP_DAYS = 5
TRANSIENT_LLM_ERRORS = (
    "RateLimitError",
    "APIConnectionError",
    "APITimeoutError",
    "TransientLLMError",
    "JSONDecodeError",
)


@dataclass(slots=True)
class StepOutcome:
    """What a step produced: counters for the admin and a human-readable log."""

    result: dict[str, Any] = field(default_factory=dict)
    lines: list[str] = field(default_factory=list)
    error: str = ""
    transient: bool = False

    def log(self, line: str) -> None:
        self.lines.append(line)


class BackfillService:
    """Lifecycle of a run: plan → steps → finish. Execution of one step: ``execute``."""

    # --- planning ------------------------------------------------------------------

    @staticmethod
    def instruments_for(run: BackfillRun):
        queryset = Instrument.objects.filter(is_active=True, is_tracked=True).exclude(
            fmp_coverage=QualityStatus.NOT_COVERED
        )
        if run.tickers:
            queryset = queryset.filter(ticker__in=[t.upper() for t in run.tickers])
        return queryset.order_by("ticker")

    @transaction.atomic
    def plan(self, run: BackfillRun) -> list[BackfillStep]:
        """Create the pending steps of a run and mark it running. Idempotent per run."""
        if run.steps.exists():
            return list(run.steps.filter(status=BackfillStep.Status.PENDING))
        parts = [p for p in run.parts if p in BackfillPart.values]
        steps: list[BackfillStep] = []
        instruments = list(self.instruments_for(run))
        for part in parts:
            if part in MARKET_WIDE_PARTS:
                steps.append(BackfillStep(run=run, kind=part))
            elif part in PER_INSTRUMENT_PARTS:
                steps.extend(
                    BackfillStep(run=run, kind=part, instrument=instrument)
                    for instrument in instruments
                    if not (instrument.is_etf and part != BackfillPart.PRICES)
                )
        BackfillStep.objects.bulk_create(steps)
        run.status = BackfillRun.Status.RUNNING
        run.started_at = timezone.now()
        run.steps_total = len(steps)
        run.save(update_fields=["status", "started_at", "steps_total", "updated_at"])
        return steps

    def cancel(self, run: BackfillRun) -> int:
        """Stop a run: pending steps are skipped, running ones finish on their own."""
        skipped = run.steps.filter(status=BackfillStep.Status.PENDING).update(
            status=BackfillStep.Status.SKIPPED, finished_at=timezone.now()
        )
        BackfillRun.objects.filter(id=run.id).update(
            status=BackfillRun.Status.CANCELLED,
            steps_skipped=F("steps_skipped") + skipped,
            finished_at=timezone.now(),
        )
        return skipped

    def reset_failed(self, run: BackfillRun) -> list[BackfillStep]:
        """Put failed steps back to pending so they can be queued again."""
        failed = list(run.steps.filter(status=BackfillStep.Status.FAILED))
        if not failed:
            return []
        run.steps.filter(id__in=[s.id for s in failed]).update(
            status=BackfillStep.Status.PENDING, error="", finished_at=None
        )
        BackfillRun.objects.filter(id=run.id).update(
            status=BackfillRun.Status.RUNNING,
            steps_failed=F("steps_failed") - len(failed),
            finished_at=None,
        )
        return failed

    # --- bookkeeping ---------------------------------------------------------------

    @staticmethod
    def add_step(run: BackfillRun, **fields: Any) -> BackfillStep:
        """Append a step discovered while running (e.g. one LLM view per new filing)."""
        step = BackfillStep.objects.create(run=run, **fields)
        BackfillRun.objects.filter(id=run.id).update(steps_total=F("steps_total") + 1)
        return step

    @staticmethod
    def record(step: BackfillStep, status: str, outcome: StepOutcome) -> None:
        step.status = status
        step.result = outcome.result
        step.error = outcome.error
        step.log = "\n".join(outcome.lines)
        step.finished_at = timezone.now() if status != BackfillStep.Status.RETRYING else None
        step.save(update_fields=["status", "result", "error", "log", "finished_at", "updated_at"])
        counter = {
            BackfillStep.Status.DONE: "steps_done",
            BackfillStep.Status.FAILED: "steps_failed",
            BackfillStep.Status.SKIPPED: "steps_skipped",
        }.get(status)
        if counter:
            BackfillRun.objects.filter(id=step.run_id).update(**{counter: F(counter) + 1})
            BackfillService.finish_if_complete(step.run_id)

    @staticmethod
    def finish_if_complete(run_id) -> bool:
        """Close the run once every step is finished; safe under concurrent steps."""
        finished = F("steps_done") + F("steps_failed") + F("steps_skipped")
        base = BackfillRun.objects.filter(
            id=run_id, status=BackfillRun.Status.RUNNING, steps_total__lte=finished
        )
        now = timezone.now()
        if base.filter(steps_failed=0).update(status=BackfillRun.Status.DONE, finished_at=now):
            return BackfillService._after_finish(run_id)
        if base.filter(steps_failed__gt=0).update(
            status=BackfillRun.Status.DONE_WITH_ERRORS, finished_at=now
        ):
            return BackfillService._after_finish(run_id)
        return False

    @staticmethod
    def _after_finish(run_id) -> bool:
        bump("market")
        bump("signals")
        logger.info("backfill finished", extra={"run": str(run_id)})
        return True

    # --- execution -----------------------------------------------------------------

    def execute(self, step: BackfillStep) -> StepOutcome:
        """Run one step against the provider; never raises for provider/LLM errors."""
        run = step.run
        handler: Callable[[BackfillStep, BackfillRun, StepOutcome], None] = {
            BackfillStep.Kind.PRICES: self._prices,
            BackfillStep.Kind.FILINGS: self._filings,
            BackfillStep.Kind.FUNDAMENTALS: self._fundamentals,
            BackfillStep.Kind.COMPANY: self._company,
            BackfillStep.Kind.NEWS: self._news,
            BackfillStep.Kind.MACRO: self._macro,
            BackfillStep.Kind.CALENDAR: self._calendar,
            BackfillStep.Kind.VIEW: self._view,
        }[step.kind]
        outcome = StepOutcome()
        handler(step, run, outcome)
        return outcome

    @staticmethod
    def _client() -> FMPClient:
        return get_fmp_client()

    @staticmethod
    def _days_back(run: BackfillRun, extra: int = 0) -> int:
        return max(1, (date.today() - run.period_start).days + extra)

    def _prices(self, step: BackfillStep, run: BackfillRun, out: StepOutcome) -> None:
        start = run.period_start - timedelta(days=PRICE_OVERLAP_DAYS)
        ok, error = PriceService().sync_from_fmp(step.instrument, self._client(), start=start)
        out.result = {"from": start.isoformat()}
        out.log(f"prices since {start}: {'ok' if ok else error}")
        if not ok:
            out.error = error

    def _filings(self, step: BackfillStep, run: BackfillRun, out: StepOutcome) -> None:
        service = FilingService()
        created, error = service.discover_from_fmp(
            step.instrument,
            self._client(),
            start=run.period_start.isoformat(),
            available_from=run.started_at,
        )
        out.log(f"discovered {len(created)} new filing(s)" + (f" ({error})" if error else ""))
        downloaded = 0
        for filing in created:
            ok, err = service.download(filing, self._client())
            out.log(f"{filing.form} {filing.filing_date}: {'parsed' if ok else err}")
            if ok:
                downloaded += 1
                self.add_step(
                    run, kind=BackfillStep.Kind.VIEW, instrument=filing.instrument, filing=filing
                )
        out.result = {
            "discovered": len(created),
            "parsed": downloaded,
            "filing_ids": [str(f.id) for f in created],
        }
        if error and not created:
            out.error = error

    def _fundamentals(self, step: BackfillStep, run: BackfillRun, out: StepOutcome) -> None:
        client = self._client()
        instrument = step.instrument
        results = {
            "profile": InstrumentService().sync_profile(instrument, client),
            "fundamentals": FundamentalService().sync_from_fmp(instrument, client),
            "estimates": EstimateService().sync_from_fmp(instrument, client),
            "consensus": AnalystConsensusService().sync_from_fmp(instrument, client),
        }
        for name, (ok, error) in results.items():
            out.log(f"{name}: {'ok' if ok else error}")
        out.result = {name: ok for name, (ok, _) in results.items()}
        if not results["fundamentals"][0]:
            out.error = results["fundamentals"][1]

    def _company(self, step: BackfillStep, run: BackfillRun, out: StepOutcome) -> None:
        client = self._client()
        service = CompanyDataService()
        out.result = {
            "snapshot": service.sync_snapshot(step.instrument, client),
            "history": service.sync_history(step.instrument, client),
            "segments": service.sync_segments(step.instrument, client),
            "insiders": service.sync_insiders(step.instrument, client),
        }
        out.log(", ".join(f"{k}={v}" for k, v in out.result.items()))

    def _news(self, step: BackfillStep, run: BackfillRun, out: StepOutcome) -> None:
        count = CompanyDataService().sync_news(step.instrument, self._client())
        out.result = {"items": count, "partial": True}
        out.log(f"{count} recent item(s); the provider keeps no full archive of the period")

    def _macro(self, step: BackfillStep, run: BackfillRun, out: StepOutcome) -> None:
        client = self._client()
        service = MacroService()
        days = self._days_back(run, extra=7)
        sectors = sorted(
            {s for s in self.instruments_for(run).values_list("sector", flat=True) if s}
        )
        out.result = {
            "treasury": service.sync_treasury(client, days=days),
            "indicators": service.sync_indicators(client),
            "risk_premium": service.sync_risk_premium(client),
            "sector_snapshots": service.sync_sector_snapshots(client),
            "sector_history": service.sync_sector_history(client, sectors, days=days),
            "index_membership": service.sync_index_membership(client),
            "benchmark_weights": service.sync_benchmark_weights(client),
        }
        out.log(", ".join(f"{k}={v}" for k, v in out.result.items()))

    def _calendar(self, step: BackfillStep, run: BackfillRun, out: StepOutcome) -> None:
        client = self._client()
        service = CalendarService()
        instruments = list(self.instruments_for(run).filter(is_etf=False))
        days = self._days_back(run)
        out.result = {
            "corporate": service.sync_market_wide(client, instruments, days_back=days),
            "filings_8k": service.sync_8k(client, instruments, days_back=days),
            "macro": service.sync_macro(client),
        }
        out.log(", ".join(f"{k}={v}" for k, v in out.result.items()))

    def _view(self, step: BackfillStep, run: BackfillRun, out: StepOutcome) -> None:
        filing = Filing.objects.select_related("instrument").get(id=step.filing_id)
        view, error = ViewService().generate_for_filing(filing, get_generator())
        if view is not None:
            out.result = {
                "view_id": str(view.id),
                "view_bps": view.view_bps,
                "confidence": view.confidence,
                "existing": error == "exists",
            }
            out.log(f"view {view.view_bps:+d} bps, confidence {view.confidence}")
            return
        out.error = error
        out.transient = error.startswith(TRANSIENT_LLM_ERRORS)
        out.log(f"LLM stage failed: {error}")

    # --- reporting -----------------------------------------------------------------

    @staticmethod
    def summary(run: BackfillRun) -> dict[str, Any]:
        """Counters for the admin progress panel."""
        by_kind: dict[str, dict[str, int]] = {}
        for row in run.steps.values("kind", "status"):
            by_kind.setdefault(row["kind"], {})
            by_kind[row["kind"]][row["status"]] = by_kind[row["kind"]].get(row["status"], 0) + 1
        steps = run.steps.select_related("instrument", "filing")
        active = steps.filter(
            Q(status=BackfillStep.Status.RUNNING) | Q(status=BackfillStep.Status.RETRYING)
        )
        failed = steps.filter(status=BackfillStep.Status.FAILED).order_by("-finished_at")
        recent = steps.filter(finished_at__isnull=False).order_by("-finished_at")
        return {
            "status": run.status,
            "percent": run.progress_percent,
            "total": run.steps_total,
            "done": run.steps_done,
            "failed": run.steps_failed,
            "skipped": run.steps_skipped,
            "started_at": run.started_at.isoformat() if run.started_at else None,
            "finished_at": run.finished_at.isoformat() if run.finished_at else None,
            "by_kind": by_kind,
            "active": [str(s) for s in active[:20]],
            "failed_steps": [BackfillService._step_row(s) for s in failed[:50]],
            "recent": [BackfillService._step_row(s) for s in recent[:25]],
        }

    @staticmethod
    def _step_row(step: BackfillStep) -> dict[str, Any]:
        return {
            "id": str(step.id),
            "kind": step.kind,
            "target": str(step.filing or step.instrument or "market-wide"),
            "status": step.status,
            "attempts": step.attempts,
            "seconds": step.duration_seconds,
            "result": step.result,
            "error": step.error,
            "finished_at": step.finished_at.isoformat() if step.finished_at else None,
        }
