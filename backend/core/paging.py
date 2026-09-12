"""Offset paging for list endpoints that keep an array response shape.

``?limit=&offset=`` slice the queryset; without ``limit`` the full list is returned (older
clients). The total is always reported in the ``X-Total-Count`` header so infinite-scroll
tables know where the list ends.
"""

from dataclasses import dataclass

from django.db.models import QuerySet
from rest_framework.request import Request

MAX_LIMIT = 500


@dataclass(frozen=True, slots=True)
class Slice:
    rows: list
    total: int
    limit: int | None
    offset: int

    @property
    def headers(self) -> dict[str, str]:
        return {"X-Total-Count": str(self.total)}


def slice_page(request: Request, queryset: QuerySet, default_limit: int | None = None) -> Slice:
    params = request.query_params
    try:
        limit = int(params["limit"]) if params.get("limit") else default_limit
        offset = max(0, int(params.get("offset", 0) or 0))
    except ValueError:
        limit, offset = default_limit, 0
    total = queryset.count()
    if limit is None:
        return Slice(list(queryset), total, None, 0)
    limit = max(1, min(limit, MAX_LIMIT))
    return Slice(list(queryset[offset : offset + limit]), total, limit, offset)
