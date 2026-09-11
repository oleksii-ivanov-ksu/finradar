from django.db.models import QuerySet

from apps.portfolios.models import Portfolio
from apps.users.models import InvestorProfileVersion, User


class PortfolioService:
    @staticmethod
    def for_user(user: User) -> QuerySet[Portfolio]:
        return Portfolio.objects.filter(owner=user).select_related("profile_version")

    @staticmethod
    def get_for_user(portfolio_id, user: User) -> Portfolio | None:
        return (
            Portfolio.objects.filter(id=portfolio_id, owner=user)
            .select_related("profile_version")
            .first()
        )

    def create(
        self,
        user: User,
        *,
        name: str,
        kind: str = Portfolio.Kind.DEMO,
        profile_version: InvestorProfileVersion | None = None,
        **fields,
    ) -> Portfolio:
        return Portfolio.objects.create(
            owner=user, name=name, kind=kind, profile_version=profile_version, **fields
        )
