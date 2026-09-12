from datetime import date

import pytest

from apps.users.models import User
from apps.users.services import ProfileMapper, ProfileService
from apps.users.services.profile_service import ProfileBlockedError
from apps.users.services.questionnaire import (
    band_for,
    composite_score,
    need_fit,
    required_return_pct,
)
from apps.users.use_cases.create_demo_user import DEMO_ANSWERS

pytestmark = pytest.mark.django_db

CAUTIOUS = {
    **DEMO_ANSWERS,
    "experience": "none",
    "instruments": [],
    "quiz_diversification": "same",
    "quiz_recovery": "50",
    "quiz_filing": "quarterly",
    "wealth_share": "over_50",
    "income_stability": "unstable",
    "emergency_fund": "none",
    "liquidity_need": "likely",
    "horizon": "3",
    "self_word": "very_cautious",
    "sure_vs_gamble": "sure",
    "range_choice": "r1",
    "drawdown": "sell_all",
    "regret": "loss_hurts",
    "comfort_check": "1",
    "loss_lottery": "never",
    "goal": "preserve",
    "max_position": "0.08",
    "max_sector": "0.25",
    "min_cash": "0.20",
}
BOLD = {
    **DEMO_ANSWERS,
    "experience": "pro",
    "instruments": ["stocks", "derivatives", "index_funds", "bonds"],
    "lived_drawdown": "bought_more",
    "wealth_share": "under_10",
    "income_stability": "stable",
    "emergency_fund": "over_6m",
    "liquidity_need": "unlikely",
    "horizon": "15",
    "age_band": "under_30",
    "self_word": "risk_taker",
    "sure_vs_gamble": "gamble",
    "range_choice": "r5",
    "drawdown": "buy_more",
    "regret": "missed_hurts",
    "comfort_check": "5",
    "loss_lottery": "100",
    "goal": "aggressive_growth",
    "max_position": "0.25",
    "max_sector": "0.50",
    "min_cash": "0",
}


def test_demo_answers_map_to_balanced():
    params = ProfileMapper.map(DEMO_ANSWERS)
    assert params.band == "balanced" and params.risk_tolerance == "moderate"
    assert params.max_position_weight == 0.15 and params.sigma_scale == 1.0
    assert params.covariance_window_months == 36 and params.rebalance_frequency == "quarterly"
    assert params.excluded_industries == ["tobacco"] and params.overrides == {}
    assert params.loss_aversion == 2.0 and params.behaviour["explanation_depth"] == "numbers"
    assert (params.range_floor_pct, params.range_ceiling_pct) == (-15.0, 20.0)
    assert ProfileMapper.validate(DEMO_ANSWERS) == []


def test_extremes_and_overrides():
    cautious = ProfileMapper.map(CAUTIOUS)
    assert cautious.band == "defensive" and cautious.score == 0
    assert cautious.sigma_scale == 1.5 and cautious.default_tilt == 0.0
    assert cautious.min_cash_weight == 0.20 and cautious.loss_aversion is None
    assert cautious.overrides == {}  # 8 % / 25 % / 20 % cash are the defensive defaults
    bold = ProfileMapper.map(BOLD)
    assert bold.band == "aggressive" and bold.score == 100
    assert bold.covariance_window_months == 60 and bold.knowledge_score == 100
    # an explicit 10 % cap on an aggressive profile is recorded as an override
    capped = ProfileMapper.map({**BOLD, "max_position": "0.10"})
    assert capped.max_position_weight == 0.10 and capped.overrides == {"max_position_weight": 0.25}


def test_capacity_bounds_tolerance_and_knowledge_penalty():
    assert composite_score(100, 30, 100) == 30  # capacity binds
    assert composite_score(100, 100, 40) == 40  # tolerance binds
    assert composite_score(0, 100, 100) == 82  # low knowledge: at most one band down
    assert [band_for(s) for s in (0, 19, 20, 40, 60, 80, 100)] == [
        "defensive",
        "defensive",
        "cautious",
        "balanced",
        "growth",
        "aggressive",
        "aggressive",
    ]
    rich_but_nervous = ProfileMapper.map({**DEMO_ANSWERS, "wealth_share": "over_50"})
    assert rich_but_nervous.capacity_score < ProfileMapper.map(DEMO_ANSWERS).capacity_score


def test_required_return_and_need_fit():
    today = date(2026, 1, 1)
    assert required_return_pct(
        10_000, 20_000, date(2036, 1, 1), None, today=today
    ) == pytest.approx(7.2, abs=0.1)
    assert required_return_pct(10_000, 5_000, date(2036, 1, 1), None, today=today) == 0.0
    assert required_return_pct(None, 5_000, date(2036, 1, 1), None, today=today) is None
    assert required_return_pct(0, 12_000, date(2036, 1, 1), 100, today=today) == 0.0
    assert need_fit(5.0, "growth", 9.0, 28.0) == "within"
    assert need_fit(15.0, "growth", 9.0, 28.0) == "stretch"
    assert need_fit(40.0, "growth", 9.0, 28.0) == "unrealistic"
    assert need_fit(40.0, "income", 9.0, 28.0) == "not_needed"
    params = ProfileMapper.map(
        {**DEMO_ANSWERS, "budget": "10000", "target_amount": "200000", "target_date": "2030-01-01"},
        today=today,
    )
    assert params.need_fit == "unrealistic" and params.required_return_pct > 28


def test_flags():
    def codes(answers: dict) -> set[str]:
        return {f.code for f in ProfileMapper.flags(answers, ProfileMapper.map(answers))}

    assert codes(DEMO_ANSWERS) == set()
    assert "short_horizon_equities" in codes({**DEMO_ANSWERS, "horizon": "1"})
    assert "liquidity_vs_horizon" in codes(
        {**DEMO_ANSWERS, "liquidity_need": "likely", "horizon": "15"}
    )
    assert "sell_all_on_drawdown" in codes({**DEMO_ANSWERS, "drawdown": "sell_all"})
    assert "goal_vs_band" in codes({**CAUTIOUS, "goal": "aggressive_growth"})
    assert "tolerance_above_capacity" in codes(
        {
            **BOLD,
            "wealth_share": "over_50",
            "income_stability": "unstable",
            "emergency_fund": "none",
        }
    )
    novice = {
        **BOLD,
        "experience": "none",
        "instruments": [],
        "quiz_diversification": "same",
        "quiz_recovery": "50",
        "quiz_filing": "quarterly",
    }
    assert "novice_aggressive" in codes(novice)


def test_validation_respects_visibility():
    assert (
        ProfileMapper.validate({**DEMO_ANSWERS, "experience": "none", "lived_drawdown": ""}) == []
    )
    errors = ProfileMapper.validate({**DEMO_ANSWERS, "goal": "moon"})
    assert errors and "goal" in errors[0]
    errors = ProfileMapper.validate({**DEMO_ANSWERS, "budget": "-5"})
    assert errors and "budget" in errors[0]
    missing = ProfileMapper.validate({"experience": "none"})
    assert len(missing) > 10


def test_profile_versions_diff_and_blocking():
    user = User.objects.create_user(email="a@b.c", password="secret123")
    service = ProfileService()
    first = service.create_version(user, DEMO_ANSWERS)
    second = service.create_version(user, {**DEMO_ANSWERS, "max_position": "0.10"})
    assert (first.version, second.version) == (1, 2)
    assert ProfileService.current(user).id == second.id
    changes = {c["field"]: c for c in ProfileService.diff(first, second)}
    assert changes["max_position_weight"]["to"] == 0.1
    assert len(ProfileMapper.explain(ProfileService.parameters(second))) == 7
    with pytest.raises(ProfileBlockedError):
        service.create_version(user, {**DEMO_ANSWERS, "horizon": "1"})
    third = service.create_version(
        user, {**DEMO_ANSWERS, "horizon": "1"}, accepted_flags=["short_horizon_equities"]
    )
    assert third.consistency_flags[0]["accepted"] is True and third.rebalance_frequency == "monthly"


def test_new_version_is_adopted_by_the_users_portfolios():
    from apps.portfolios.tests.factories import PortfolioFactory

    portfolio = PortfolioFactory()
    service = ProfileService()
    first = service.create_version(portfolio.owner, DEMO_ANSWERS)
    portfolio.refresh_from_db()
    assert portfolio.profile_version_id == first.id
    second = service.create_version(portfolio.owner, {**DEMO_ANSWERS, "max_position": "0.10"})
    portfolio.refresh_from_db()
    assert portfolio.profile_version_id == second.id
