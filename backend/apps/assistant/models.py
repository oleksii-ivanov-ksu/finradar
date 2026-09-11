"""Sofia: contextual assistant sessions. Messages keep the citations the model used so
every explanation stays traceable to view / evidence IDs (never free-text lookups)."""

from django.conf import settings
from django.db import models

from apps.portfolios.models import Portfolio
from core.models import BaseModel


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
    text = models.TextField()
    citations = models.JSONField(
        default=list, blank=True
    )  # [{view_id, ticker, filing_type, filing_date, quote?, position?}]
    model = models.CharField(max_length=120, blank=True)
    input_tokens = models.PositiveIntegerField(default=0)
    output_tokens = models.PositiveIntegerField(default=0)
    context_digest = models.CharField(max_length=16, blank=True)

    class Meta:
        ordering = ["created_at"]
