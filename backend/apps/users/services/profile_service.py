"""Profile versions: create from answers, re-derive parameters, diff versions, drafts."""

from dataclasses import asdict
from decimal import Decimal
from typing import Any

from django.db import transaction
from django.db.models import Max
from django.utils.translation import gettext as _

from apps.users.models import InvestorProfileVersion, ProfileDraft, User
from apps.users.services.questionnaire import (
    BAND_DEFAULTS,
    QUESTIONNAIRE_VERSION,
    RANGES,
    Flag,
    ProfileMapper,
    ProfileParameters,
)

DIFF_FIELDS = (
    "band",
    "score",
    "knowledge_score",
    "capacity_score",
    "tolerance_score",
    "goal",
    "horizon_years",
    "max_position_weight",
    "max_sector_weight",
    "min_cash_weight",
    "excluded_sectors",
    "excluded_industries",
    "excluded_tickers",
    "budget_amount",
    "target_amount",
    "target_date",
    "need_fit",
)


def _dec(value: float | None, places: str = "0.0001") -> Decimal | None:
    return None if value is None else Decimal(str(value)).quantize(Decimal(places))


def _num(value: Any) -> Any:
    if isinstance(value, Decimal):
        return float(value)
    if hasattr(value, "isoformat"):
        return value.isoformat()
    return value


class ProfileBlockedError(ValueError):
    """A ``block`` consistency flag was not accepted."""

    def __init__(self, message: str, flags: list[Flag]) -> None:
        super().__init__(message)
        self.flags = flags


class ProfileService:
    @staticmethod
    def current(user: User) -> InvestorProfileVersion | None:
        return user.profile_versions.order_by("-version").first()

    @staticmethod
    def parameters(profile: InvestorProfileVersion) -> ProfileParameters:
        """Re-build the dataclass from stored columns (never from answers: versions are frozen)."""
        band = profile.band or "balanced"
        defaults = BAND_DEFAULTS[band]
        return ProfileParameters(
            questionnaire_version=profile.questionnaire_version,
            band=band,
            score=profile.score,
            knowledge_score=profile.knowledge_score,
            capacity_score=profile.capacity_score,
            tolerance_score=profile.tolerance_score,
            risk_tolerance=profile.risk_tolerance,
            goal=profile.goal,
            horizon_years=profile.horizon_years,
            drawdown_reaction=profile.drawdown_reaction,
            excluded_sectors=list(profile.excluded_sectors or []),
            excluded_industries=list(profile.excluded_industries or []),
            excluded_tickers=list(profile.excluded_tickers or []),
            max_position_weight=float(profile.max_position_weight),
            max_sector_weight=float(profile.max_sector_weight),
            min_cash_weight=float(profile.min_cash_weight),
            sigma_scale=float(profile.sigma_scale),
            covariance_window_months=profile.covariance_window_months,
            rebalance_frequency=profile.rebalance_frequency,
            default_tilt=float(profile.default_tilt)
            if profile.default_tilt is not None
            else defaults["tilt"],
            loss_aversion=None if profile.loss_aversion is None else float(profile.loss_aversion),
            behaviour=dict(profile.behaviour or {}),
            budget_amount=None if profile.budget_amount is None else float(profile.budget_amount),
            contribution_monthly=(
                None
                if profile.contribution_monthly is None
                else float(profile.contribution_monthly)
            ),
            target_amount=None if profile.target_amount is None else float(profile.target_amount),
            target_date=profile.target_date,
            required_return_pct=(
                None if profile.required_return_pct is None else float(profile.required_return_pct)
            ),
            need_fit=profile.need_fit or "not_needed",
            range_floor_pct=float(profile.range_floor_pct),
            range_ceiling_pct=float(profile.range_ceiling_pct),
            overrides=dict(profile.overrides or {}),
        )

    @staticmethod
    def derive(
        answers: dict, *, reference: tuple[float, float] | None = None
    ) -> tuple[ProfileParameters, list[Flag]]:
        params = ProfileMapper.map(answers, reference=reference)
        return params, ProfileMapper.flags(answers, params)

    @transaction.atomic
    def create_version(
        self,
        user: User,
        answers: dict,
        *,
        accepted_flags: list[str] | None = None,
        reference: tuple[float, float] | None = None,
        derived_from: InvestorProfileVersion | None = None,
    ) -> InvestorProfileVersion:
        errors = ProfileMapper.validate(answers)
        if errors:
            raise ValueError(errors[0])
        params, flags = self.derive(answers, reference=reference)
        accepted = set(accepted_flags or [])
        blocking = [f for f in flags if f.severity == "block" and f.code not in accepted]
        if blocking:
            raise ProfileBlockedError(
                _("Please review the flagged answers or confirm them to continue."), flags
            )
        last = user.profile_versions.aggregate(v=Max("version"))["v"] or 0
        profile = InvestorProfileVersion.objects.create(
            user=user,
            version=last + 1,
            questionnaire_version=QUESTIONNAIRE_VERSION,
            answers=answers,
            score=params.score,
            knowledge_score=params.knowledge_score,
            capacity_score=params.capacity_score,
            tolerance_score=params.tolerance_score,
            band=params.band,
            risk_tolerance=params.risk_tolerance,
            goal=params.goal,
            horizon_years=params.horizon_years,
            drawdown_reaction=params.drawdown_reaction,
            excluded_sectors=params.excluded_sectors,
            excluded_industries=params.excluded_industries,
            excluded_tickers=params.excluded_tickers,
            max_position_weight=_dec(params.max_position_weight),
            max_sector_weight=_dec(params.max_sector_weight),
            min_cash_weight=_dec(params.min_cash_weight),
            sigma_scale=_dec(params.sigma_scale, "0.01"),
            covariance_window_months=params.covariance_window_months,
            rebalance_frequency=params.rebalance_frequency,
            default_tilt=_dec(params.default_tilt, "0.1"),
            loss_aversion=_dec(params.loss_aversion, "0.1"),
            behaviour=params.behaviour,
            budget_amount=_dec(params.budget_amount, "0.01"),
            contribution_monthly=_dec(params.contribution_monthly, "0.01"),
            target_amount=_dec(params.target_amount, "0.01"),
            target_date=params.target_date,
            required_return_pct=_dec(params.required_return_pct, "0.1"),
            need_fit=params.need_fit,
            range_floor_pct=_dec(params.range_floor_pct, "0.1"),
            range_ceiling_pct=_dec(params.range_ceiling_pct, "0.1"),
            overrides=params.overrides,
            consistency_flags=[
                {**asdict(f), "accepted": f.code in accepted or f.severity != "block"}
                for f in flags
            ],
            derived_from=derived_from,
        )
        ProfileDraft.objects.filter(user=user).delete()
        # Every portfolio of the person adopts the new version (a per-portfolio mandate
        # override is a later feature); open proposals go stale through ``is_stale``.
        from apps.portfolios.models import Portfolio

        Portfolio.objects.filter(owner=user).update(profile_version=profile)
        return profile

    @staticmethod
    def diff(
        previous: InvestorProfileVersion | None, current: InvestorProfileVersion
    ) -> list[dict[str, Any]]:
        if previous is None:
            return []
        changes = []
        for name in DIFF_FIELDS:
            before, after = _num(getattr(previous, name)), _num(getattr(current, name))
            if before != after:
                changes.append({"field": name, "from": before, "to": after})
        return changes

    @staticmethod
    def range_for(profile: InvestorProfileVersion) -> tuple[float, float]:
        if profile.questionnaire_version == "1.0":
            return RANGES["r3"]
        return float(profile.range_floor_pct), float(profile.range_ceiling_pct)


class ProfileDraftService:
    @staticmethod
    def get(user: User) -> ProfileDraft | None:
        return ProfileDraft.objects.filter(user=user).first()

    @staticmethod
    def put(user: User, answers: dict, block: str) -> ProfileDraft:
        draft, _created = ProfileDraft.objects.update_or_create(
            user=user,
            defaults={
                "answers": answers,
                "block": block[:16],
                "questionnaire_version": QUESTIONNAIRE_VERSION,
            },
        )
        return draft

    @staticmethod
    def delete(user: User) -> None:
        ProfileDraft.objects.filter(user=user).delete()
