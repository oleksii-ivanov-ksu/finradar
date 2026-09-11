"""Portfolios, positions and the transaction ledger.

Accounting positions (what the user actually holds) are kept strictly apart from target
weights (``ProposalVersion``, phase 5): saving a plan never creates a trade. Cash is a
first-class balance so that deposits, fees and dividends are visible in the ledger.
"""

from decimal import Decimal

from django.conf import settings
from django.db import models

from apps.market.models import Instrument
from apps.users.models import InvestorProfileVersion
from core.models import BaseModel


class Portfolio(BaseModel):
    class Kind(models.TextChoices):
        DEMO = "demo", "демо"
        MODEL = "model", "цільовий"
        IMPORTED = "imported", "імпортований"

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
        BUY = "buy", "Купівля"
        SELL = "sell", "Продаж"
        DIVIDEND = "dividend", "Дивіденд"
        DEPOSIT = "deposit", "Поповнення"
        WITHDRAWAL = "withdrawal", "Виведення"
        FEE = "fee", "Комісія"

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
