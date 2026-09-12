import pytest

from apps.users.models import User
from apps.users.services import ProfileMapper, ProfileService
from apps.users.use_cases.create_demo_user import DEMO_ANSWERS

pytestmark = pytest.mark.django_db


def test_mapper_scores_and_maps_moderate_profile():
    params = ProfileMapper.map(DEMO_ANSWERS)
    assert params.risk_tolerance == "moderate" and params.label == "moderate"
    assert params.max_position_weight == 0.15 and params.sigma_scale == 1.0
    assert params.covariance_window_months == 36 and params.rebalance_frequency == "quarterly"
    assert params.excluded_sectors == ["Tobacco", "Gambling"]


def test_mapper_extremes_and_validation():
    cautious = ProfileMapper.map(
        {
            "experience": "none",
            "goal": "preserve",
            "horizon": "1",
            "drawdown": "sell_all",
            "liquidity": "likely",
            "max_position": "0.05",
        }
    )
    assert (
        cautious.risk_tolerance == "low"
        and cautious.score == 0
        and cautious.sigma_scale == 1.5
        and cautious.rebalance_frequency == "monthly"
    )
    bold = ProfileMapper.map(
        {
            "experience": "pro",
            "goal": "aggressive_growth",
            "horizon": "15",
            "drawdown": "buy_more",
            "liquidity": "unlikely",
            "max_position": "0.25",
        }
    )
    assert (
        bold.risk_tolerance == "high" and bold.score == 100 and bold.covariance_window_months == 60
    )
    assert ProfileMapper.validate({"experience": "none"})[0] is False
    assert ProfileMapper.validate({**DEMO_ANSWERS, "goal": "moon"})[0] is False
    assert ProfileMapper.validate(DEMO_ANSWERS) == (True, "")


def test_profile_versions_increment():
    user = User.objects.create_user(email="a@b.c", password="secret123")
    service = ProfileService()
    first = service.create_version(user, DEMO_ANSWERS)
    second = service.create_version(user, {**DEMO_ANSWERS, "drawdown": "buy_more"})
    assert (first.version, second.version) == (1, 2)
    assert ProfileService.current(user).id == second.id
    assert len(ProfileMapper.explain(ProfileService.parameters(second))) == 4
