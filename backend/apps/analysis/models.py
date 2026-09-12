"""Views produced by the one-stage pipeline, their evidence, and the runs that made them.

An ``InvestmentView`` is the unit the whole system explains: weight ← view ← evidence
← filing. ``available_at`` is inherited from the filing (a view cannot be known before
its filing was public); ``published_at`` is when the view was generated.
"""

from django.db import models

from apps.market.models import DataSource, Filing, Instrument
from core.models import BaseModel, PointInTimeModel


class MethodRun(BaseModel):
    """One execution of the analytic method on one filing (reproducibility record)."""

    class Status(models.TextChoices):
        QUEUED = "queued", "Queued"
        RUNNING = "running", "Running"
        READY = "ready", "Ready"
        FAILED = "failed", "Failed"

    filing = models.ForeignKey(
        Filing, on_delete=models.CASCADE, related_name="runs", null=True, blank=True
    )
    method_version = models.CharField(max_length=32)
    architecture_id = models.CharField(max_length=32)
    model = models.CharField(max_length=120)
    prompt_version = models.CharField(max_length=32, blank=True)
    prompt_hash = models.CharField(max_length=64, blank=True)
    config = models.JSONField(default=dict, blank=True)
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.QUEUED)
    started_at = models.DateTimeField(null=True, blank=True)
    finished_at = models.DateTimeField(null=True, blank=True)
    input_tokens = models.PositiveIntegerField(default=0)
    output_tokens = models.PositiveIntegerField(default=0)
    error = models.TextField(blank=True)
    source = models.CharField(max_length=16, choices=DataSource.choices, default=DataSource.FMP)

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["status"]),
            models.Index(fields=["filing", "method_version"]),
        ]

    def __str__(self) -> str:
        return f"{self.method_version} {self.filing_id} {self.status}"


class InvestmentView(PointInTimeModel, BaseModel):
    class Confidence(models.TextChoices):
        HIGH = "high", "high"
        MEDIUM = "medium", "medium"
        LOW = "low", "low"

    instrument = models.ForeignKey(Instrument, on_delete=models.CASCADE, related_name="views")
    filing = models.ForeignKey(
        Filing, on_delete=models.SET_NULL, related_name="views", null=True, blank=True
    )
    run = models.ForeignKey(
        MethodRun, on_delete=models.SET_NULL, related_name="views", null=True, blank=True
    )
    architecture_id = models.CharField(max_length=32, db_index=True)
    source = models.CharField(max_length=16, choices=DataSource.choices)

    filing_type = models.CharField(max_length=8)
    filing_date = models.DateField()
    fiscal_period = models.CharField(max_length=16, blank=True)
    view_date = models.DateField(db_index=True)  # first day the view may be acted upon

    view_bps = models.SmallIntegerField()
    confidence = models.CharField(max_length=8, choices=Confidence.choices)
    reasoning = models.TextField()
    quant = models.JSONField(default=dict, blank=True)  # QuantContext as sent to the model
    grounding = models.JSONField(
        default=dict, blank=True
    )  # {total_quotes, grounded, dropped, threshold}
    model = models.CharField(max_length=120, blank=True)

    class Meta:
        unique_together = [
            ("instrument", "filing_type", "filing_date", "architecture_id", "source")
        ]
        ordering = ["instrument", "-view_date"]
        indexes = [
            models.Index(fields=["instrument", "-view_date"]),
            models.Index(fields=["available_at"]),
        ]

    def __str__(self) -> str:
        return f"{self.instrument.ticker} {self.filing_type} {self.filing_date}: {self.view_bps:+d} bps ({self.confidence})"

    @property
    def edgar_url(self) -> str:
        return self.filing.edgar_url if self.filing else ""


class Evidence(BaseModel):
    """A quote the model cited, with the result of grounding it in the filing text."""

    class Method(models.TextChoices):
        EXACT = "exact", "Exact"
        FUZZY = "fuzzy", "Fuzzy"
        NONE = "none", "Not found"
        EMPTY = "empty", "Empty"
        UNVERIFIED = "unverified", "Not verified (document unavailable)"
        CORPUS = "corpus", "Verified by the research pipeline"

    view = models.ForeignKey(InvestmentView, on_delete=models.CASCADE, related_name="evidence")
    position = models.PositiveSmallIntegerField()
    quote = models.TextField()
    grounded = models.BooleanField()
    score = models.FloatField(default=0.0)
    method = models.CharField(max_length=16, choices=Method.choices)

    class Meta:
        ordering = ["view", "position"]
        unique_together = [("view", "position")]
