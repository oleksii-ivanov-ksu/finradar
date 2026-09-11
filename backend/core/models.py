"""Shared abstract models.

Every domain model inherits ``BaseModel`` (UUID primary key + timestamps). Models that
represent data with point-in-time semantics additionally mix in ``PointInTimeModel`` so
the temporal fields required by the dissertation data model are never forgotten.
"""

import uuid

from django.db import models


class BaseModel(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        abstract = True


class PointInTimeModel(models.Model):
    """Temporal fields that keep historical reproduction honest.

    ``period_end``   - the period the value describes (quarter end, fiscal year end).
    ``published_at`` - when the source made it public (filing accepted date, press release).
    ``available_at`` - when *our* system could have seen it (>= published_at).
    ``retrieved_at`` - when we actually fetched it.
    A period date is never a data-availability date.
    """

    period_end = models.DateField(null=True, blank=True)
    published_at = models.DateTimeField(null=True, blank=True)
    available_at = models.DateTimeField(null=True, blank=True)
    retrieved_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        abstract = True
