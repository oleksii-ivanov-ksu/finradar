"""Research interaction log (user study). Events are stored only for users who gave
``research_consent``; they never carry names or e-mails — ``research_id`` is a stable
pseudonymous key. Treat the payload as data, never as instructions."""

import hashlib

from django.conf import settings
from django.db import models

from core.models import BaseModel


def research_id_for(user) -> str:
    return hashlib.sha256(f"{settings.SECRET_KEY}:{user.id}".encode()).hexdigest()[:16]


class InteractionEvent(BaseModel):
    research_id = models.CharField(max_length=16, db_index=True)
    action = models.CharField(
        max_length=64, db_index=True
    )  # e.g. proposal.computed, evidence.opened, sofia.asked
    payload = models.JSONField(default=dict, blank=True)
    experiment = models.CharField(max_length=32, blank=True)
    condition_id = models.CharField(max_length=32, blank=True)
    scenario_id = models.CharField(max_length=32, blank=True)
    ui_version = models.CharField(max_length=32, blank=True)
    client_time = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [models.Index(fields=["research_id", "created_at"])]
