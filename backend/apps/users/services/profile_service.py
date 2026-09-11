from django.db import transaction
from django.db.models import Max

from apps.users.models import InvestorProfileVersion, User
from apps.users.services.questionnaire import ProfileMapper, ProfileParameters


class ProfileService:
    @staticmethod
    def current(user: User) -> InvestorProfileVersion | None:
        return user.profile_versions.order_by("-version").first()

    @staticmethod
    def parameters(profile: InvestorProfileVersion) -> ProfileParameters:
        return ProfileParameters(
            score=profile.score,
            risk_tolerance=profile.risk_tolerance,
            goal=profile.goal,
            horizon_years=profile.horizon_years,
            drawdown_reaction=profile.drawdown_reaction,
            excluded_sectors=list(profile.excluded_sectors),
            max_position_weight=float(profile.max_position_weight),
            sigma_scale=float(profile.sigma_scale),
            covariance_window_months=profile.covariance_window_months,
            rebalance_frequency=profile.rebalance_frequency,
        )

    @transaction.atomic
    def create_version(self, user: User, answers: dict) -> InvestorProfileVersion:
        params = ProfileMapper.map(answers)
        last = user.profile_versions.aggregate(v=Max("version"))["v"] or 0
        return InvestorProfileVersion.objects.create(
            user=user,
            version=last + 1,
            answers=answers,
            score=params.score,
            risk_tolerance=params.risk_tolerance,
            goal=params.goal,
            horizon_years=params.horizon_years,
            drawdown_reaction=params.drawdown_reaction,
            excluded_sectors=params.excluded_sectors,
            excluded_tickers=[str(t).upper() for t in answers.get("excluded_tickers") or []],
            max_position_weight=params.max_position_weight,
            sigma_scale=params.sigma_scale,
            covariance_window_months=params.covariance_window_months,
            rebalance_frequency=params.rebalance_frequency,
        )
