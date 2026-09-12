import logging

from celery import shared_task
from django.dispatch import receiver

from apps.analysis.tasks import view_generated
from apps.portfolios.models import ProposalVersion
from apps.portfolios.services import DemoActivityService, NotificationService, ProposalService
from apps.portfolios.services.demo_activity import summarize

logger = logging.getLogger(__name__)


@shared_task(name="portfolios.compute_proposal")
def compute_proposal(proposal_id: str) -> str:
    proposal = (
        ProposalVersion.objects.select_related("portfolio", "profile_version", "portfolio__owner")
        .filter(id=proposal_id)
        .first()
    )
    if proposal is None:
        return "missing"
    ok, error = ProposalService().compute(proposal)
    NotificationService().notify_proposal(proposal)
    return "ok" if ok else error


@receiver(view_generated)
def _on_view_generated(sender, view, **kwargs) -> None:
    NotificationService().notify_new_view(view)


# --- the living demo portfolio (beat: setup_periodic_tasks) -----------------------------


@shared_task(name="portfolios.demo_deposit")
def demo_deposit() -> dict:
    """Daily: the demo investor adds 100–200 $ of cash."""
    found = DemoActivityService.demo_portfolio()
    if found is None:
        return {"skipped": "no demo portfolio"}
    _, portfolio = found
    result = DemoActivityService().deposit(portfolio)
    logger.info("demo deposit: %s", result)
    return summarize([result])


@shared_task(name="portfolios.demo_rebalance")
def demo_rebalance(rotate: bool = False) -> dict:
    """Weekdays: rebalance the demo portfolio with the method and apply the plan;
    with ``rotate`` (once a week) first swap one company for another."""
    found = DemoActivityService.demo_portfolio()
    if found is None:
        return {"skipped": "no demo portfolio"}
    user, portfolio = found
    service = DemoActivityService()
    result = service.rotate(user, portfolio) if rotate else service.rebalance(user, portfolio)
    logger.info("demo %s: %s", result.action, result)
    return summarize([result])
