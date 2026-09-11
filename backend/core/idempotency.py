"""Idempotency-key helper for POST endpoints that create computations or decisions.

Usage inside a view::

    key = request.headers.get("Idempotency-Key")
    cached = idempotency.get(request.user.id, key)
    if cached is not None:
        return Response(cached)
    ...
    idempotency.store(request.user.id, key, payload)
"""

from django.core.cache import cache

_TTL_SECONDS = 60 * 60 * 24


def _cache_key(user_id, key: str) -> str:
    return f"idem:{user_id}:{key}"


def get(user_id, key: str | None) -> dict | None:
    if not key:
        return None
    return cache.get(_cache_key(user_id, key))


def store(user_id, key: str | None, payload: dict) -> None:
    if key:
        cache.set(_cache_key(user_id, key), payload, _TTL_SECONDS)
