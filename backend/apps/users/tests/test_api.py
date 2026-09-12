import pytest
from django.urls import reverse

from apps.market.tests.factories import InstrumentFactory
from apps.portfolios.models import Portfolio
from apps.users.models import User
from apps.users.use_cases.create_demo_user import DEMO_ANSWERS

pytestmark = pytest.mark.django_db


def test_register_and_me(api_client):
    response = api_client.post(
        reverse("users:register"),
        {
            "email": "new@example.com",
            "password": "Str0ngPassw0rd!",
            "display_name": "Олексій Іванов",
        },
    )
    assert (
        response.status_code == 201
        and response.data["access"]
        and response.data["user"]["initials"] == "ОІ"
    )
    api_client.credentials(HTTP_AUTHORIZATION=f"Bearer {response.data['access']}")
    assert api_client.get(reverse("users:me")).data["email"] == "new@example.com"
    duplicate = api_client.post(
        reverse("users:register"), {"email": "NEW@example.com", "password": "Str0ngPassw0rd!"}
    )
    assert duplicate.status_code == 400


def test_demo_login_seeds_profile_and_portfolio(api_client, monkeypatch):
    for ticker in ("AMZN", "CAT", "CVX", "BAC", "TXN", "WMT", "AMGN", "NFLX"):
        InstrumentFactory(ticker=ticker, is_tracked=False)
    from apps.market import tasks

    monkeypatch.setattr(tasks.activate_instrument, "delay", lambda *a: None)
    response = api_client.post(reverse("users:demo-login"))
    assert response.status_code == 201 and response.data["user"]["is_demo"] is True
    user = User.objects.get(email=response.data["user"]["email"])
    portfolio = Portfolio.objects.get(owner=user)
    assert (
        portfolio.positions.count() == 8
        and portfolio.cash > 0
        and portfolio.profile_version.risk_tolerance == "moderate"
    )


def test_profile_flow(api_client):
    user = User.objects.create_user(email="p@x.y", password="secret123")
    api_client.force_authenticate(user)
    assert api_client.get(reverse("users:profile")).status_code == 404
    assert len(api_client.get(reverse("users:questionnaire")).data["questions"]) == 7
    preview = api_client.post(
        reverse("users:profile-preview"), {"answers": DEMO_ANSWERS}, format="json"
    )
    assert preview.status_code == 200 and preview.data["label"] == "moderate"
    created = api_client.post(reverse("users:profile"), {"answers": DEMO_ANSWERS}, format="json")
    assert (
        created.status_code == 201 and created.data["version"] == 1 and created.data["explanation"]
    )
    bad = api_client.post(
        reverse("users:profile"), {"answers": {"experience": "none"}}, format="json"
    )
    assert bad.status_code == 400 and "error" in bad.data
    assert len(api_client.get(reverse("users:profile-versions")).data) == 1
