"""Celery tasks of the analysis pipeline; wired to ``market.filing_parsed``."""

import logging

from celery import shared_task
from django.db import transaction
from django.dispatch import Signal, receiver

from apps.analysis.services import ViewService, get_generator
from apps.market.models import Filing
from apps.market.tasks import filing_parsed

logger = logging.getLogger(__name__)
view_generated = Signal()  # sent with ``view=<InvestmentView>`` after a live view is stored


class InvestmentViewSender:
    """Sender marker for ``view_generated``."""


@shared_task(name="analysis.generate_view_for_filing", bind=True, max_retries=2, retry_backoff=300)
def generate_view_for_filing(self, filing_id: str, force: bool = False) -> str:
    filing = Filing.objects.select_related("instrument").filter(id=filing_id).first()
    if filing is None:
        return "missing"
    view, error = ViewService().generate_for_filing(filing, get_generator(), force=force)
    if view is not None and error == "":
        view_generated.send(sender=InvestmentViewSender, view=view)
    transient = (
        "RateLimitError",
        "APIConnectionError",
        "APITimeoutError",
        "TransientLLMError",
        "JSONDecodeError",
    )
    if view is None and error.startswith(transient):
        raise self.retry(countdown=300 * (2**self.request.retries))
    return "ok" if view is not None else error


@shared_task(name="analysis.backfill_views")
def backfill_views(ticker: str | None = None, limit: int = 200) -> int:
    """Queue generation for parsed filings that have no live view yet."""
    filings = Filing.objects.filter(
        status=Filing.Status.PARSED, instrument__is_tracked=True
    ).exclude(views__source="fmp")
    if ticker:
        filings = filings.filter(instrument__ticker=ticker.upper())
    count = 0
    for filing in filings.order_by("-filing_date")[:limit]:
        generate_view_for_filing.delay(str(filing.id))
        count += 1
    return count


@receiver(filing_parsed)
def _on_filing_parsed(sender, filing: Filing, **kwargs) -> None:
    transaction.on_commit(lambda: generate_view_for_filing.delay(str(filing.id)))
