"""Per-user request quota for Sofia: a per-minute burst limit and a weekly budget.

Fixed windows on the shared cache (Redis in production, LocMem in tests). Every question
costs one unit in both windows; a failed model call refunds it. The state names the moment
each window resets so the interface can tell the person exactly when to come back.
"""

import logging
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

from django.conf import settings
from django.core.cache import cache

logger = logging.getLogger(__name__)

MINUTE = 60
WEEK = 7 * 24 * 3600


@dataclass(frozen=True, slots=True)
class WindowState:
    scope: str  # "minute" | "week"
    limit: int
    used: int
    reset_at: datetime

    @property
    def remaining(self) -> int:
        return max(0, self.limit - self.used)

    @property
    def retry_after(self) -> int:
        return max(1, int((self.reset_at - datetime.now(UTC)).total_seconds()) + 1)

    def as_dict(self) -> dict:
        return {
            "scope": self.scope,
            "limit": self.limit,
            "used": min(self.used, self.limit),
            "remaining": self.remaining,
            "reset_at": self.reset_at.isoformat(),
        }


@dataclass(frozen=True, slots=True)
class QuotaState:
    minute: WindowState
    week: WindowState

    @property
    def exhausted(self) -> WindowState | None:
        """The window that blocks the request (the longer one wins when both are hit)."""
        if self.week.remaining <= 0:
            return self.week
        if self.minute.remaining <= 0:
            return self.minute
        return None

    def as_dict(self) -> dict:
        blocked = self.exhausted
        return {
            "minute": self.minute.as_dict(),
            "week": self.week.as_dict(),
            "allowed": blocked is None,
            "blocked_by": blocked.scope if blocked else None,
            "retry_after": blocked.retry_after if blocked else 0,
        }


def _windows(now: datetime) -> tuple[tuple[str, datetime], tuple[str, datetime]]:
    minute_start = now.replace(second=0, microsecond=0)
    week_start = (now - timedelta(days=now.weekday())).replace(
        hour=0, minute=0, second=0, microsecond=0
    )
    return (
        (minute_start.strftime("%Y%m%d%H%M"), minute_start + timedelta(minutes=1)),
        (week_start.strftime("%G-W%V"), week_start + timedelta(days=7)),
    )


class AssistantQuota:
    def __init__(self, per_minute: int | None = None, per_week: int | None = None) -> None:
        self.per_minute = per_minute or int(settings.ASSISTANT_RATE_PER_MINUTE)
        self.per_week = per_week or int(settings.ASSISTANT_RATE_PER_WEEK)

    @staticmethod
    def _key(user_id, scope: str, window: str) -> str:
        return f"sofia:quota:{user_id}:{scope}:{window}"

    def state(self, user) -> QuotaState:
        now = datetime.now(UTC)
        (minute_id, minute_reset), (week_id, week_reset) = _windows(now)
        used_minute = int(cache.get(self._key(user.id, "m", minute_id), 0) or 0)
        used_week = int(cache.get(self._key(user.id, "w", week_id), 0) or 0)
        return QuotaState(
            minute=WindowState("minute", self.per_minute, used_minute, minute_reset),
            week=WindowState("week", self.per_week, used_week, week_reset),
        )

    def consume(self, user) -> tuple[bool, QuotaState]:
        """Charge one request. ``(False, state)`` when a window is full — nothing is charged."""
        before = self.state(user)
        if before.exhausted is not None:
            return False, before
        now = datetime.now(UTC)
        (minute_id, _), (week_id, _) = _windows(now)
        self._incr(self._key(user.id, "m", minute_id), 2 * MINUTE)
        self._incr(self._key(user.id, "w", week_id), WEEK + 24 * 3600)
        return True, self.state(user)

    def refund(self, user) -> None:
        """Give the unit back (the model call failed, the person got no answer)."""
        now = datetime.now(UTC)
        (minute_id, _), (week_id, _) = _windows(now)
        for key in (self._key(user.id, "m", minute_id), self._key(user.id, "w", week_id)):
            try:
                if int(cache.get(key, 0) or 0) > 0:
                    cache.decr(key)
            except ValueError:  # key expired between get and decr
                continue

    @staticmethod
    def _incr(key: str, ttl: int) -> int:
        cache.add(key, 0, ttl)
        try:
            return cache.incr(key)
        except ValueError:  # expired between add and incr
            cache.set(key, 1, ttl)
            return 1


__all__ = ["AssistantQuota", "QuotaState", "WindowState"]
