"""Delete a user together with everything the system holds about them.

Django cascades most of it, but ``ProposalVersion.profile_version`` is PROTECTed (saved
decisions must stay reproducible while a portfolio exists), so portfolios go first and the
user row last. Research interaction events are keyed by a pseudonymous id and are removed
here as well unless the caller asks to keep them.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, field

from django.db import transaction

from apps.assistant.models import AssistantAction, ChatSession
from apps.portfolios.models import Decision, Notification, Portfolio, ProposalVersion
from apps.research.models import InteractionEvent, research_id_for
from apps.users.models import InvestorProfileVersion, User

logger = logging.getLogger(__name__)


@dataclass(frozen=True, slots=True)
class DeletionReport:
    """What a deletion removed (or would remove), by model label."""

    email: str
    counts: dict[str, int] = field(default_factory=dict)

    @property
    def total(self) -> int:
        return sum(self.counts.values())


class AccountDeletionService:
    def preview(self, user: User, *, keep_research_events: bool = False) -> DeletionReport:
        """Counts of the rows that ``delete`` would remove, without touching anything."""
        portfolios = Portfolio.objects.filter(owner=user)
        counts = {
            "portfolios": portfolios.count(),
            "proposals": ProposalVersion.objects.filter(portfolio__in=portfolios).count(),
            "decisions": Decision.objects.filter(proposal__portfolio__in=portfolios).count(),
            "notifications": Notification.objects.filter(user=user).count(),
            "chat_sessions": ChatSession.objects.filter(user=user).count(),
            "assistant_actions": AssistantAction.objects.filter(user=user).count(),
            "profile_versions": InvestorProfileVersion.objects.filter(user=user).count(),
        }
        if not keep_research_events:
            counts["research_events"] = InteractionEvent.objects.filter(
                research_id=research_id_for(user)
            ).count()
        return DeletionReport(email=user.email, counts=counts)

    @transaction.atomic
    def delete(self, user: User, *, keep_research_events: bool = False) -> DeletionReport:
        report = self.preview(user, keep_research_events=keep_research_events)
        if not keep_research_events:
            InteractionEvent.objects.filter(research_id=research_id_for(user)).delete()
        # portfolios first: they cascade positions, transactions, proposals and decisions
        # and release the PROTECTed profile versions
        Portfolio.objects.filter(owner=user).delete()
        # the user row cascades profile versions/draft, chats, actions and notifications
        user.delete()
        logger.info("deleted user %s: %s", report.email, report.counts)
        return report
