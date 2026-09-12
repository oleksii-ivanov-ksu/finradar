"""Portfolios, positions and the transaction ledger.

Accounting positions (what the user actually holds) are kept strictly apart from target
weights (``ProposalVersion``, phase 5): saving a plan never creates a trade. Cash is a
first-class balance so that deposits, fees and dividends are visible in the ledger.
"""

from decimal import Decimal

from django.conf import settings
from django.db import models
from django.utils.translation import gettext_lazy as _

from apps.market.models import Instrument
from apps.users.models import InvestorProfileVersion
from core.models import BaseModel


class Portfolio(BaseModel):
    class Kind(models.TextChoices):
        DEMO = "demo", _("demo")
        MODEL = "model", _("model")
        IMPORTED = "imported", _("imported")

    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="portfolios"
    )
    name = models.CharField(max_length=120)
    kind = models.CharField(max_length=12, choices=Kind.choices, default=Kind.DEMO)
    currency = models.CharField(max_length=3, default="USD")
    cash = models.DecimalField(max_digits=16, decimal_places=2, default=Decimal("0"))
    profile_version = models.ForeignKey(
        InvestorProfileVersion,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="portfolios",
    )
    benchmark = models.CharField(max_length=12, default="SPY")
    description = models.CharField(max_length=300, blank=True)
    target_amount = models.DecimalField(max_digits=16, decimal_places=2, null=True, blank=True)
    target_date = models.DateField(null=True, blank=True)
    history_incomplete = models.BooleanField(default=False)
    # The accepted plan (target weights). Accepting never trades: positions stay as they are.
    active_proposal = models.ForeignKey(
        "ProposalVersion", on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )

    class Meta:
        ordering = ["created_at"]

    def __str__(self) -> str:
        return f"{self.name} ({self.owner_id})"


class Position(BaseModel):
    """Current holding, maintained by ``TransactionService`` (never edited directly)."""

    portfolio = models.ForeignKey(Portfolio, on_delete=models.CASCADE, related_name="positions")
    instrument = models.ForeignKey(Instrument, on_delete=models.PROTECT, related_name="+")
    quantity = models.DecimalField(max_digits=18, decimal_places=6, default=Decimal("0"))
    avg_cost = models.DecimalField(max_digits=14, decimal_places=4, default=Decimal("0"))

    class Meta:
        unique_together = [("portfolio", "instrument")]
        ordering = ["instrument__ticker"]

    @property
    def invested(self) -> Decimal:
        return (self.quantity * self.avg_cost).quantize(Decimal("0.01"))


class Transaction(BaseModel):
    class Kind(models.TextChoices):
        BUY = "buy", _("Buy")
        SELL = "sell", _("Sell")
        DIVIDEND = "dividend", _("Dividend")
        DEPOSIT = "deposit", _("Deposit")
        WITHDRAWAL = "withdrawal", _("Withdrawal")
        FEE = "fee", _("Fee")

    portfolio = models.ForeignKey(Portfolio, on_delete=models.CASCADE, related_name="transactions")
    kind = models.CharField(max_length=12, choices=Kind.choices)
    instrument = models.ForeignKey(
        Instrument, on_delete=models.PROTECT, null=True, blank=True, related_name="+"
    )
    quantity = models.DecimalField(max_digits=18, decimal_places=6, default=Decimal("0"))
    price = models.DecimalField(max_digits=14, decimal_places=4, default=Decimal("0"))
    amount = models.DecimalField(max_digits=16, decimal_places=2)  # cash effect, signed
    fee = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal("0"))
    cash_after = models.DecimalField(max_digits=16, decimal_places=2)
    executed_at = models.DateTimeField()
    note = models.CharField(max_length=300, blank=True)
    import_id = models.CharField(max_length=64, blank=True)

    class Meta:
        ordering = ["-executed_at", "-created_at"]
        indexes = [models.Index(fields=["portfolio", "executed_at"])]


class ProposalVersion(BaseModel):
    """A computed target allocation for a portfolio (never a trade).

    Everything needed to reproduce and explain it is stored: the profile version, the
    parameters, the base and target weights, per-ticker reasons linking to the views
    (by ID), the final-constraint report and the ex-ante metrics.
    """

    class Status(models.TextChoices):
        QUEUED = "queued", _("queued")
        RUNNING = "running", _("running")
        READY = "ready", _("ready")
        FAILED = "failed", _("failed")
        STALE = "stale", _("stale")

    portfolio = models.ForeignKey(Portfolio, on_delete=models.CASCADE, related_name="proposals")
    profile_version = models.ForeignKey(
        InvestorProfileVersion, on_delete=models.PROTECT, related_name="proposals"
    )
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, related_name="+"
    )
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.QUEUED)
    as_of = models.DateField()
    params = models.JSONField(default=dict)  # tilt_strength, method, extra_tickers, lookback_days
    universe = models.JSONField(default=list)  # tickers considered
    base_weights = models.JSONField(default=dict)  # current market-value weights (%)
    target_weights = models.JSONField(default=dict)  # proposed weights (%)
    reasons = models.JSONField(
        default=list
    )  # per ticker: status, view_id, view_bps, confidence, delta
    constraints = models.JSONField(default=dict)  # ConstraintReport as dict
    metrics = models.JSONField(default=dict)  # ex-ante before/after
    error = models.TextField(blank=True)
    portfolio_snapshot_at = models.DateTimeField(null=True, blank=True)
    expires_at = models.DateTimeField(null=True, blank=True)
    finished_at = models.DateTimeField(null=True, blank=True)
    # Set when the person applied the plan in the demo ledger (batch of buy/sell rows tagged
    # with ``applied_import_id``). Accepting alone never trades.
    applied_at = models.DateTimeField(null=True, blank=True)
    applied_import_id = models.CharField(max_length=64, blank=True)
    applied_summary = models.JSONField(default=dict, blank=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self) -> str:
        return f"proposal {self.id} ({self.status})"


class Decision(BaseModel):
    class Action(models.TextChoices):
        ACCEPT = "accept", _("accepted")
        REJECT = "reject", _("rejected")
        DEFER = "defer", _("deferred")
        RESTORE = "restore", _("restored")

    proposal = models.ForeignKey(
        ProposalVersion, on_delete=models.CASCADE, related_name="decisions"
    )
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, related_name="decisions"
    )
    action = models.CharField(max_length=12, choices=Action.choices)
    reason = models.CharField(max_length=500, blank=True)

    class Meta:
        ordering = ["-created_at"]


class Notification(BaseModel):
    """In-app notification (new filing signal for a held company, proposal ready/stale)."""

    class Kind(models.TextChoices):
        NEW_SIGNAL = "new_signal", _("New filing signal")
        PROPOSAL_READY = "proposal_ready", _("Proposal computed")
        PROPOSAL_STALE = "proposal_stale", _("Proposal is stale")
        LIMIT_BREACH = "limit_breach", _("Share limit exceeded")

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="notifications"
    )
    portfolio = models.ForeignKey(
        Portfolio, on_delete=models.CASCADE, related_name="notifications", null=True, blank=True
    )
    kind = models.CharField(max_length=20, choices=Kind.choices)
    title = models.CharField(max_length=200)
    text = models.CharField(max_length=500, blank=True)
    payload = models.JSONField(default=dict, blank=True)
    dedupe_key = models.CharField(max_length=120, blank=True)
    read_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [models.Index(fields=["user", "read_at"])]
        unique_together = [("user", "dedupe_key")]
