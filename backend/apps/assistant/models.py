"""Sofia: contextual assistant sessions, messages and prepared actions.

Messages keep the citations the model used so every explanation stays traceable to
view / evidence IDs (never free-text lookups). ``blocks`` is the ordered render list the
interface draws (tables, cards, confirmation prompts); ``tool_calls`` is the audit of what
the model asked the system for.

An :class:`AssistantAction` is an action Sofia *prepared* on the person's request. It is
executed only after an explicit confirmation in the interface, bound to the hash of the
arguments that were shown — the model's output never reaches the database directly.
"""

import hashlib
import json

from django.conf import settings
from django.db import models
from django.utils import timezone

from apps.portfolios.models import Portfolio
from core.models import BaseModel


def canonical_args_hash(args: dict) -> str:
    """SHA-256 of the canonical JSON of the arguments shown on a confirmation card."""
    payload = json.dumps(args, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(payload.encode()).hexdigest()


class ChatSession(BaseModel):
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="chat_sessions"
    )
    portfolio = models.ForeignKey(
        Portfolio, on_delete=models.CASCADE, related_name="chat_sessions", null=True, blank=True
    )
    as_of = models.DateField(null=True, blank=True)
    title = models.CharField(max_length=120, blank=True)

    class Meta:
        ordering = ["-updated_at"]


class ChatMessage(BaseModel):
    class Role(models.TextChoices):
        USER = "user", "user"
        ASSISTANT = "assistant", "assistant"

    session = models.ForeignKey(ChatSession, on_delete=models.CASCADE, related_name="messages")
    role = models.CharField(max_length=12, choices=Role.choices)
    text = models.TextField(blank=True)
    citations = models.JSONField(
        default=list, blank=True
    )  # [{view_id, ticker, filing_type, filing_date, quote?, position?}]
    blocks = models.JSONField(default=list, blank=True)  # [{type, id, data, meta}]
    tool_calls = models.JSONField(default=list, blank=True)  # [{name, ms, ok, error?}]
    model = models.CharField(max_length=120, blank=True)
    input_tokens = models.PositiveIntegerField(default=0)
    output_tokens = models.PositiveIntegerField(default=0)
    context_digest = models.CharField(max_length=16, blank=True)

    class Meta:
        ordering = ["created_at"]


class AssistantAction(BaseModel):
    """A prepared action: validated arguments, a dry-run preview, and its lifecycle."""

    class Status(models.TextChoices):
        PENDING = "pending", "pending"
        RUNNING = "running", "running"
        EXECUTED = "executed", "executed"
        CANCELLED = "cancelled", "cancelled"
        EXPIRED = "expired", "expired"
        FAILED = "failed", "failed"
        SUPERSEDED = "superseded", "superseded"

    session = models.ForeignKey(ChatSession, on_delete=models.CASCADE, related_name="actions")
    message = models.ForeignKey(
        ChatMessage, on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="assistant_actions"
    )
    portfolio = models.ForeignKey(
        Portfolio, on_delete=models.CASCADE, null=True, blank=True, related_name="+"
    )
    tool = models.CharField(max_length=64)
    args = models.JSONField(default=dict)
    args_hash = models.CharField(max_length=64)
    preview = models.JSONField(default=dict, blank=True)
    risk = models.CharField(max_length=8, default="low")
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.PENDING)
    result = models.JSONField(default=dict, blank=True)
    error = models.TextField(blank=True)
    idempotency_key = models.CharField(max_length=64, blank=True)
    expires_at = models.DateTimeField()
    confirmed_at = models.DateTimeField(null=True, blank=True)
    finished_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [models.Index(fields=["session", "status"])]

    @property
    def is_expired(self) -> bool:
        return self.status == self.Status.PENDING and self.expires_at <= timezone.now()
