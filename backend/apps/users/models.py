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

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="profile_versions")
    version = models.PositiveIntegerField()
    answers = models.JSONField(default=dict)
    score = models.PositiveSmallIntegerField(default=50)  # 0..100
    risk_tolerance = models.CharField(max_length=12, choices=RiskTolerance.choices)
    goal = models.CharField(max_length=32, blank=True)
    horizon_years = models.PositiveSmallIntegerField(default=5)
    drawdown_reaction = models.CharField(max_length=16, blank=True)
    excluded_sectors = models.JSONField(default=list, blank=True)
    excluded_tickers = models.JSONField(default=list, blank=True)
    max_position_weight = models.DecimalField(max_digits=5, decimal_places=4, default="0.1500")
    sigma_scale = models.DecimalField(max_digits=4, decimal_places=2, default="1.00")
    covariance_window_months = models.PositiveSmallIntegerField(default=36)
    rebalance_frequency = models.CharField(max_length=12, default="quarterly")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = [("user", "version")]
        ordering = ["user", "-version"]

    def __str__(self) -> str:
        return f"{self.user_id} v{self.version} ({self.risk_tolerance})"
