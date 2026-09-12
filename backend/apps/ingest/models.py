"""Operator-driven backfill of provider data after a pause.

A ``BackfillRun`` is a request to reload the missed period for the tracked universe; it
is broken into ``BackfillStep`` rows (one per instrument × part, plus market-wide parts
and one per filing for the LLM stage) so the admin can show progress, per-step results
and errors. Steps are the log: the tasks never write to files.
"""

from django.conf import settings
from django.db import models

from core.models import BaseModel


class BackfillPart(models.TextChoices):
    PRICES = "prices", "Prices (daily bars)"
    FILINGS = "filings", "Filings 10-K/10-Q → download → view"
    FUNDAMENTALS = "fundamentals", "Profile, fundamentals, estimates, consensus"
    COMPANY = "company", "Company metrics, history, segments, insiders"
    MACRO = "macro", "Rates, indicators, sectors, benchmarks"
    CALENDAR = "calendar", "Earnings/dividends/splits calendars, 8-K, macro events"
    NEWS = "news", "News (recent items only — the provider keeps no full archive)"


PER_INSTRUMENT_PARTS = (
    BackfillPart.PRICES,
    BackfillPart.FILINGS,
    BackfillPart.FUNDAMENTALS,
    BackfillPart.COMPANY,
    BackfillPart.NEWS,
)
MARKET_WIDE_PARTS = (BackfillPart.MACRO, BackfillPart.CALENDAR)


class BackfillRun(BaseModel):
    class Status(models.TextChoices):
        PENDING = "pending", "Pending"
        RUNNING = "running", "Running"
        DONE = "done", "Done"
        DONE_WITH_ERRORS = "done_with_errors", "Done with errors"
        CANCELLED = "cancelled", "Cancelled"

    period_start = models.DateField(help_text="First day of the missed period.")
    period_end = models.DateField(help_text="Last day of the missed period (usually today).")
    parts = models.JSONField(default=list, help_text="Which data families to reload.")
    tickers = models.JSONField(
        default=list, blank=True, help_text="Empty = every tracked instrument."
    )
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.PENDING)
    steps_total = models.PositiveIntegerField(default=0)
    steps_done = models.PositiveIntegerField(default=0)
    steps_failed = models.PositiveIntegerField(default=0)
    steps_skipped = models.PositiveIntegerField(default=0)
    started_at = models.DateTimeField(null=True, blank=True)
    finished_at = models.DateTimeField(null=True, blank=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL
    )
    note = models.TextField(blank=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self) -> str:
        return f"Backfill {self.period_start}…{self.period_end} ({self.status})"

    @property
    def steps_finished(self) -> int:
        return self.steps_done + self.steps_failed + self.steps_skipped

    @property
    def progress_percent(self) -> int:
        if not self.steps_total:
            return 0
        return min(100, round(100 * self.steps_finished / self.steps_total))

    @property
    def is_active(self) -> bool:
        return self.status in (self.Status.PENDING, self.Status.RUNNING)


class BackfillStep(BaseModel):
    class Kind(models.TextChoices):
        PRICES = BackfillPart.PRICES.value, "prices"
        FILINGS = BackfillPart.FILINGS.value, "filings"
        FUNDAMENTALS = BackfillPart.FUNDAMENTALS.value, "fundamentals"
        COMPANY = BackfillPart.COMPANY.value, "company"
        NEWS = BackfillPart.NEWS.value, "news"
        MACRO = BackfillPart.MACRO.value, "macro"
        CALENDAR = BackfillPart.CALENDAR.value, "calendar"
        VIEW = "view", "view (LLM)"

    class Status(models.TextChoices):
        PENDING = "pending", "Pending"
        RUNNING = "running", "Running"
        RETRYING = "retrying", "Retrying"
        DONE = "done", "Done"
        FAILED = "failed", "Failed"
        SKIPPED = "skipped", "Skipped"

    run = models.ForeignKey(BackfillRun, on_delete=models.CASCADE, related_name="steps")
    kind = models.CharField(max_length=16, choices=Kind.choices)
    instrument = models.ForeignKey(
        "market.Instrument", null=True, blank=True, on_delete=models.CASCADE, related_name="+"
    )
    filing = models.ForeignKey(
        "market.Filing", null=True, blank=True, on_delete=models.CASCADE, related_name="+"
    )
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.PENDING)
    attempts = models.PositiveSmallIntegerField(default=0)
    result = models.JSONField(default=dict, blank=True)
    error = models.TextField(blank=True)
    log = models.TextField(blank=True)
    started_at = models.DateTimeField(null=True, blank=True)
    finished_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["run", "kind", "instrument__ticker"]
        indexes = [models.Index(fields=["run", "status"]), models.Index(fields=["run", "kind"])]

    def __str__(self) -> str:
        target = self.filing or self.instrument or "market-wide"
        return f"{self.kind}: {target} [{self.status}]"

    @property
    def is_finished(self) -> bool:
        return self.status in (self.Status.DONE, self.Status.FAILED, self.Status.SKIPPED)

    @property
    def duration_seconds(self) -> float | None:
        if self.started_at and self.finished_at:
            return round((self.finished_at - self.started_at).total_seconds(), 1)
        return None
