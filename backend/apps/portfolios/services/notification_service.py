"""Idempotent in-app notifications (``dedupe_key`` prevents duplicates on retries)."""

from django.db import IntegrityError, transaction
from django.utils import timezone, translation
from django.utils.translation import gettext as _

from apps.analysis.models import InvestmentView
from apps.portfolios.models import Notification, Portfolio, Position, ProposalVersion


class NotificationService:
    @staticmethod
    def for_user(user, unread_only: bool = False):
        queryset = user.notifications.select_related("portfolio")
        return queryset.filter(read_at__isnull=True) if unread_only else queryset

    @staticmethod
    def mark_read(user, ids: list | None = None) -> int:
        queryset = user.notifications.filter(read_at__isnull=True)
        if ids:
            queryset = queryset.filter(id__in=ids)
        return queryset.update(read_at=timezone.now())

    @staticmethod
    def _create(
        user,
        *,
        kind: str,
        title: str,
        text: str,
        dedupe_key: str,
        portfolio: Portfolio | None = None,
        payload: dict | None = None,
    ) -> Notification | None:
        try:
            with transaction.atomic():
                return Notification.objects.create(
                    user=user,
                    portfolio=portfolio,
                    kind=kind,
                    title=title,
                    text=text,
                    dedupe_key=dedupe_key,
                    payload=payload or {},
                )
        except IntegrityError:
            return None

    def notify_new_view(self, view: InvestmentView) -> int:
        """Tell every holder of the instrument that a new signal arrived."""
        count = 0
        holders = Position.objects.filter(
            instrument=view.instrument, quantity__gt=0
        ).select_related("portfolio", "portfolio__owner")
        for position in holders:
            user = position.portfolio.owner
            with translation.override(user.language):
                created = self._create(
                    user,
                    portfolio=position.portfolio,
                    kind=Notification.Kind.NEW_SIGNAL,
                    title=_("New report %(ticker)s: %(form)s of %(date)s")
                    % {
                        "ticker": view.instrument.ticker,
                        "form": view.filing_type,
                        "date": view.filing_date.isoformat(),
                    },
                    text=_("View %(bps)+d bps (confidence: %(conf)s). Review the proposal.")
                    % {"bps": view.view_bps, "conf": _(view.confidence)},
                    dedupe_key=f"view:{view.id}:{position.portfolio_id}",
                    payload={
                        "view_id": str(view.id),
                        "ticker": view.instrument.ticker,
                        "view_bps": view.view_bps,
                        "confidence": view.confidence,
                    },
                )
            count += created is not None
        return count

    def notify_proposal(self, proposal: ProposalVersion) -> Notification | None:
        ready = proposal.status == ProposalVersion.Status.READY
        user = proposal.portfolio.owner
        with translation.override(user.language):
            return self._create(
                user,
                portfolio=proposal.portfolio,
                kind=Notification.Kind.PROPOSAL_READY
                if ready
                else Notification.Kind.PROPOSAL_STALE,
                title=_("Proposal computed") if ready else _("Proposal computation failed"),
                text=_("Portfolio “%(name)s”: open “Optimization” to review.")
                % {"name": proposal.portfolio.name}
                if ready
                else f"{proposal.portfolio.name}: {proposal.error[:200]}",
                dedupe_key=f"proposal:{proposal.id}:{proposal.status}",
                payload={"proposal_id": str(proposal.id)},
            )
