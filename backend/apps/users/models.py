"""Custom user: email is the login identifier; ``is_demo`` marks throw-away demo accounts."""

import uuid

from django.contrib.auth.models import AbstractUser, BaseUserManager
from django.db import models
from django.utils.translation import gettext_lazy as _


class UserManager(BaseUserManager):
    use_in_migrations = True

    def _create_user(self, email: str, password: str | None, **extra):
        if not email:
            raise ValueError("Email is required")
        user = self.model(email=self.normalize_email(email), **extra)
        user.set_password(password)
        user.save(using=self._db)
        return user

    def create_user(self, email: str, password: str | None = None, **extra):
        extra.setdefault("is_staff", False)
        extra.setdefault("is_superuser", False)
        return self._create_user(email, password, **extra)

    def create_superuser(self, email: str, password: str | None = None, **extra):
        extra.setdefault("is_staff", True)
        extra.setdefault("is_superuser", True)
        return self._create_user(email, password, **extra)


class User(AbstractUser):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    username = None
    email = models.EmailField("email address", unique=True)
    display_name = models.CharField(max_length=120, blank=True)
    is_demo = models.BooleanField(default=False)
    research_consent = models.BooleanField(
        default=False, help_text="Consent to log interaction events for the user study."
    )
    language = models.CharField(
        max_length=5, default="en", choices=[("en", "English"), ("uk", "Українська")]
    )

    USERNAME_FIELD = "email"
    REQUIRED_FIELDS: list[str] = []

    objects = UserManager()

    class Meta:
        ordering = ["email"]

    def __str__(self) -> str:
        return self.email

    @property
    def initials(self) -> str:
        source = self.display_name or self.email
        parts = source.replace("@", " ").split()
        return "".join(p[0].upper() for p in parts[:2])


class InvestorProfileVersion(models.Model):
    """One version of the investor's risk profile.

    ``answers`` keeps the raw questionnaire answers; the derived fields below are what
    the optimiser consumes. A new version is created on every change so proposals can
    reference the exact profile they were built with (and go stale when it changes).
    """

    class RiskTolerance(models.TextChoices):
        LOW = "low", _("low")
        MODERATE = "moderate", _("moderate")
        HIGH = "high", _("high")

    class Band(models.TextChoices):
        DEFENSIVE = "defensive", _("very cautious")
        CAUTIOUS = "cautious", _("cautious")
        BALANCED = "balanced", _("balanced")
        GROWTH = "growth", _("growth-oriented")
        AGGRESSIVE = "aggressive", _("aggressive")

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="profile_versions")
    version = models.PositiveIntegerField()
    questionnaire_version = models.CharField(max_length=8, default="2.0")
    answers = models.JSONField(default=dict)
    score = models.PositiveSmallIntegerField(default=50)  # composite 0..100
    knowledge_score = models.PositiveSmallIntegerField(default=50)
    capacity_score = models.PositiveSmallIntegerField(default=50)
    tolerance_score = models.PositiveSmallIntegerField(default=50)
    band = models.CharField(max_length=12, choices=Band.choices, default=Band.BALANCED)
    risk_tolerance = models.CharField(max_length=12, choices=RiskTolerance.choices)
    goal = models.CharField(max_length=32, blank=True)
    horizon_years = models.PositiveSmallIntegerField(default=5)
    drawdown_reaction = models.CharField(max_length=16, blank=True)
    excluded_sectors = models.JSONField(default=list, blank=True)
    excluded_industries = models.JSONField(default=list, blank=True)
    excluded_tickers = models.JSONField(default=list, blank=True)
    max_position_weight = models.DecimalField(max_digits=5, decimal_places=4, default="0.1500")
    max_sector_weight = models.DecimalField(max_digits=5, decimal_places=4, default="0.3500")
    min_cash_weight = models.DecimalField(max_digits=5, decimal_places=4, default="0.0000")
    sigma_scale = models.DecimalField(max_digits=4, decimal_places=2, default="1.00")
    covariance_window_months = models.PositiveSmallIntegerField(default=36)
    rebalance_frequency = models.CharField(max_length=12, default="quarterly")
    default_tilt = models.DecimalField(max_digits=3, decimal_places=1, default="1.0")
    loss_aversion = models.DecimalField(max_digits=3, decimal_places=1, null=True, blank=True)
    behaviour = models.JSONField(default=dict, blank=True)
    # Money fields: owner-only in the API; reach the model only via aggregate money scope.
    budget_amount = models.DecimalField(max_digits=16, decimal_places=2, null=True, blank=True)
    contribution_monthly = models.DecimalField(
        max_digits=16, decimal_places=2, null=True, blank=True
    )
    target_amount = models.DecimalField(max_digits=16, decimal_places=2, null=True, blank=True)
    target_date = models.DateField(null=True, blank=True)
    required_return_pct = models.DecimalField(max_digits=6, decimal_places=1, null=True, blank=True)
    need_fit = models.CharField(max_length=12, blank=True, default="not_needed")
    range_floor_pct = models.DecimalField(max_digits=5, decimal_places=1, default="-15.0")
    range_ceiling_pct = models.DecimalField(max_digits=5, decimal_places=1, default="20.0")
    overrides = models.JSONField(default=dict, blank=True)
    consistency_flags = models.JSONField(default=list, blank=True)
    derived_from = models.ForeignKey(
        "self", null=True, blank=True, on_delete=models.SET_NULL, related_name="derivatives"
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = [("user", "version")]
        ordering = ["user", "-version"]

    def __str__(self) -> str:
        return f"{self.user_id} v{self.version} ({self.risk_tolerance})"


class ProfileDraft(models.Model):
    """Autosaved questionnaire state so a person can leave and resume (one per user)."""

    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name="profile_draft")
    answers = models.JSONField(default=dict)
    block = models.CharField(max_length=16, blank=True)
    questionnaire_version = models.CharField(max_length=8, default="2.0")
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self) -> str:
        return f"draft of {self.user_id} ({self.block})"
