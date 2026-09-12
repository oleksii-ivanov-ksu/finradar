"""Headline feeds: incremental market-wide sync (every 15 min) filtered to the universe,
plus general market news. Titles, publisher and link only — article bodies are never stored."""

import logging
from datetime import UTC, datetime, timedelta

from django.utils import timezone

from apps.market.models import Instrument, NewsItem
from finradar_core.data import FMPClient, FMPEmptyResponseError, FMPForbiddenError

logger = logging.getLogger(__name__)

MAX_PAGES = 12
PAGE_SIZE = 250


def parse_published(value: str | None) -> datetime | None:
    if not value:
        return None
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None
    return parsed if parsed.tzinfo else parsed.replace(tzinfo=UTC)


class NewsService:
    @staticmethod
    def upsert(row: dict, kind: str, instrument: Instrument | None, now: datetime) -> bool:
        url = (row.get("url") or "")[:600]
        published_at = parse_published(row.get("publishedDate"))
        title = (row.get("title") or "").strip()
        if not url or published_at is None or not title:
            return False
        NewsItem.objects.update_or_create(
            url=url,
            defaults={
                "instrument": instrument,
                "kind": kind,
                "published_at": published_at,
                "publisher": (row.get("publisher") or "")[:120],
                "site": (row.get("site") or "")[:120],
                "title": title[:400],
                "image": (row.get("image") or "")[:600],
                "retrieved_at": now,
            },
        )
        return True

    def sync_latest(self, client: FMPClient, lookback_hours: int = 36) -> dict[str, int]:
        """Walk the newest-first feeds until items are older than the lookback window.

        Universe filter: only rows whose symbol is a tracked company are stored (the raw
        feed covers the whole market). General news has no symbol and is stored as-is.
        """
        now = timezone.now()
        floor = now - timedelta(hours=lookback_hours)
        universe = {i.ticker: i for i in Instrument.objects.filter(is_tracked=True, is_etf=False)}
        result = {"news": 0, "press": 0, "general": 0}
        for kind, fetch, key in (
            (NewsItem.Kind.NEWS, client.stock_news_latest, "news"),
            (NewsItem.Kind.PRESS, client.press_releases_latest, "press"),
        ):
            for page in range(MAX_PAGES):
                try:
                    rows = fetch(page=page, limit=PAGE_SIZE)
                except (FMPForbiddenError, FMPEmptyResponseError):
                    break
                if not rows:
                    break
                oldest = None
                for row in rows:
                    published = parse_published(row.get("publishedDate"))
                    if published is not None:
                        oldest = published if oldest is None else min(oldest, published)
                    instrument = universe.get((row.get("symbol") or "").upper())
                    if instrument is None:
                        continue
                    if self.upsert(row, kind, instrument, now):
                        result[key] += 1
                if oldest is not None and oldest < floor:
                    break
        for page in range(3):
            try:
                rows = client.general_news_latest(page=page, limit=100)
            except (FMPForbiddenError, FMPEmptyResponseError):
                break
            if not rows:
                break
            oldest = None
            for row in rows:
                published = parse_published(row.get("publishedDate"))
                if published is not None:
                    oldest = published if oldest is None else min(oldest, published)
                if self.upsert(row, NewsItem.Kind.GENERAL, None, now):
                    result["general"] += 1
            if oldest is not None and oldest < floor:
                break
        logger.info("news synced", extra=result)
        return result

    @staticmethod
    def prune(keep_days: int = 180) -> int:
        """Keep the headline archive bounded: general news 30 days, company news ``keep_days``."""
        cutoff = timezone.now() - timedelta(days=keep_days)
        deleted, _ = NewsItem.objects.filter(published_at__lt=cutoff).delete()
        general_cutoff = timezone.now() - timedelta(days=30)
        more, _ = NewsItem.objects.filter(
            kind=NewsItem.Kind.GENERAL, published_at__lt=general_cutoff
        ).delete()
        return deleted + more
