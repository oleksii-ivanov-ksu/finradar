"""Sofia request quota: per-minute burst, weekly budget, refunds and the 429 contract."""

from datetime import UTC, datetime

import pytest
from django.core.cache import cache
from django.urls import reverse

from apps.assistant.models import ChatMessage
from apps.assistant.services import AssistantQuota, ChatService
from apps.assistant.services.quota import _windows
from apps.portfolios.tests.factories import PortfolioFactory

from .conftest import FakeToolChat, text_turn

pytestmark = pytest.mark.django_db


@pytest.fixture(autouse=True)
def _clear_cache():
    cache.clear()
    yield
    cache.clear()


def test_windows_reset_at_next_minute_and_next_monday():
    now = datetime(2026, 9, 12, 14, 30, 45, tzinfo=UTC)  # a Saturday
    (minute_id, minute_reset), (week_id, week_reset) = _windows(now)
    assert minute_id == "202609121430" and minute_reset == datetime(2026, 9, 12, 14, 31, tzinfo=UTC)
    assert week_id == "2026-W37" and week_reset == datetime(2026, 9, 14, 0, 0, tzinfo=UTC)
    assert week_reset.weekday() == 0


def test_minute_limit_blocks_then_reports_retry_after():
    user = PortfolioFactory().owner
    quota = AssistantQuota(per_minute=2, per_week=100)
    assert quota.consume(user)[0] and quota.consume(user)[0]
    allowed, blocked = quota.consume(user)
    assert not allowed and blocked.exhausted.scope == "minute"
    assert 1 <= blocked.exhausted.retry_after <= 61
    assert blocked.week.used == 2  # the blocked call was not charged
    quota.refund(user)
    assert quota.state(user).minute.used == 1 and quota.consume(user)[0]


def test_week_limit_wins_over_minute_and_names_the_date():
    user = PortfolioFactory().owner
    quota = AssistantQuota(per_minute=1, per_week=1)
    quota.consume(user)
    allowed, blocked = quota.consume(user)
    assert not allowed and blocked.exhausted.scope == "week"
    payload = blocked.as_dict()
    assert payload["allowed"] is False and payload["blocked_by"] == "week"
    assert payload["week"]["remaining"] == 0 and payload["retry_after"] > 60


def test_quota_is_per_user():
    a, b = PortfolioFactory().owner, PortfolioFactory().owner
    quota = AssistantQuota(per_minute=1, per_week=10)
    assert quota.consume(a)[0] is True
    assert quota.consume(a)[0] is False
    assert quota.consume(b)[0] is True


def test_api_returns_429_with_reset_and_refunds_on_provider_failure(
    api_client, rich_portfolio, settings, monkeypatch
):
    portfolio, _ = rich_portfolio
    settings.ASSISTANT_RATE_PER_MINUTE = 2
    settings.ASSISTANT_RATE_PER_WEEK = 50
    api_client.force_authenticate(portfolio.owner)
    from apps.assistant import views as assistant_views

    class FakeService(ChatService):
        def __init__(self):
            super().__init__(client=FakeToolChat([text_turn("ok")]), model="fake")

    monkeypatch.setattr(assistant_views, "ChatService", FakeService)
    session = ChatService.get_or_create_session(portfolio.owner, portfolio)
    url = reverse("assistant:messages", args=[session.id])
    first = api_client.post(url, {"text": "1"}, format="json")
    assert first.status_code == 201 and first["X-Sofia-Remaining-Week"] == "49"
    assert api_client.post(url, {"text": "2"}, format="json").status_code == 201
    third = api_client.post(url, {"text": "3"}, format="json")
    assert third.status_code == 429 and third.data["code"] == "rate_limited"
    assert third.data["quota"]["blocked_by"] == "minute" and "Retry-After" in third
    assert "ask again in" in third.data["error"]
    assert (
        ChatMessage.objects.filter(role="user").count() == 2
    )  # the blocked question is not stored
    quota = api_client.get(reverse("assistant:quota")).data
    assert quota["minute"]["remaining"] == 0 and quota["week"]["used"] == 2

    class Boom(ChatService):
        def __init__(self):
            super().__init__(client=FakeToolChat([]), model="fake")

        def ask(self, session, text):
            return None, "down"

    cache.clear()
    monkeypatch.setattr(assistant_views, "ChatService", Boom)
    assert api_client.post(url, {"text": "x"}, format="json").status_code == 503
    assert api_client.get(reverse("assistant:quota")).data["week"]["used"] == 0


def test_weekly_message_is_localised(api_client, rich_portfolio, settings, monkeypatch):
    portfolio, _ = rich_portfolio
    settings.ASSISTANT_RATE_PER_MINUTE = 5
    settings.ASSISTANT_RATE_PER_WEEK = 1
    api_client.force_authenticate(portfolio.owner)
    from apps.assistant import views as assistant_views

    class FakeService(ChatService):
        def __init__(self):
            super().__init__(client=FakeToolChat([text_turn("ok")]), model="fake")

    monkeypatch.setattr(assistant_views, "ChatService", FakeService)
    session = ChatService.get_or_create_session(portfolio.owner, portfolio)
    url = reverse("assistant:messages", args=[session.id])
    api_client.post(url, {"text": "1"}, format="json")
    blocked = api_client.post(url, {"text": "2"}, format="json", HTTP_ACCEPT_LANGUAGE="uk")
    assert blocked.status_code == 429 and blocked.data["quota"]["blocked_by"] == "week"
    assert "Тижневий ліміт" in blocked.data["error"]
