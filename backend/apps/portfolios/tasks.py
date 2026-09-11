import logging

from celery import shared_task

from apps.portfolios.models import ProposalVersion
from apps.portfolios.services import ProposalService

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
    return "ok" if ok else error
