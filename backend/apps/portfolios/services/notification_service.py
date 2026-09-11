"""Idempotent in-app notifications (``dedupe_key`` prevents duplicates on retries)."""

from django.db import IntegrityError, transaction
from django.utils import timezone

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
            created = self._create(
                position.portfolio.owner,
                portfolio=position.portfolio,
                kind=Notification.Kind.NEW_SIGNAL,
                title=f"Новий звіт {view.instrument.ticker}: {view.filing_type} від {view.filing_date.isoformat()}",
                text=f"Погляд {view.view_bps:+d} бп (впевненість: {view.confidence}). Перегляньте пропозицію змін.",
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
        return self._create(
            proposal.portfolio.owner,
            portfolio=proposal.portfolio,
            kind=Notification.Kind.PROPOSAL_READY if ready else Notification.Kind.PROPOSAL_STALE,
            title="Пропозицію часток обчислено" if ready else "Розрахунок пропозиції не вдався",
            text=f"Портфель «{proposal.portfolio.name}»: {'відкрийте «Оптимізацію», щоб переглянути' if ready else proposal.error[:200]}",
            dedupe_key=f"proposal:{proposal.id}:{proposal.status}",
            payload={"proposal_id": str(proposal.id)},
        )
