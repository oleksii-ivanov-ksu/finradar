"""Small helpers over the Redis-backed Django cache.

``cached(key, ttl, producer)`` memoises serialisable payloads; ``bump(namespace)``
invalidates every key built with ``versioned_key(namespace, ...)`` by rotating a
version counter (no wildcard deletes needed).
"""

from collections.abc import Callable
from typing import Any

from django.core.cache import cache

_MISSING = object()


def cached(key: str, ttl: int, producer: Callable[[], Any]) -> Any:
    value = cache.get(key, _MISSING)
    if value is _MISSING:
        value = producer()
        cache.set(key, value, ttl)
    return value


def version(namespace: str) -> int:
    key = f"cachever:{namespace}"
    cache.add(key, 1, None)
    return int(cache.get(key, 1))


def bump(namespace: str) -> None:
    key = f"cachever:{namespace}"
    cache.add(key, 1, None)
    try:
        cache.incr(key)
    except ValueError:
        cache.set(key, 2, None)


def versioned_key(namespace: str, *parts: Any) -> str:
    return f"{namespace}:v{version(namespace)}:" + ":".join(str(p) for p in parts)
