import pytest
from django.test import override_settings
from django.urls import reverse

from apps.market.tests.factories import InstrumentFactory
from apps.portfolios.models import Portfolio
from apps.users.models import User
from apps.users.use_cases.create_demo_user import DEMO_ANSWERS

pytestmark = pytest.mark.django_db


def test_register_is_disabled_by_default(api_client):
    response = api_client.post(
        reverse("users:register"), {"email": "new@example.com", "password": "Str0ngPassw0rd!"}
    )
    assert response.status_code == 403 and not User.objects.filter(email="new@example.com")


@override_settings(USERS_SELF_REGISTRATION=True)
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


def test_demo_login_is_one_shared_account(api_client, monkeypatch, settings):
    for ticker in ("AMZN", "CAT", "CVX", "BAC", "TXN", "WMT", "AMGN", "NFLX"):
        InstrumentFactory(ticker=ticker, is_tracked=False)
    from apps.market import tasks

    monkeypatch.setattr(tasks.activate_instrument, "delay", lambda *a: None)
    response = api_client.post(reverse("users:demo-login"))
    assert response.status_code == 200 and response.data["user"]["is_demo"] is True
    assert response.data["user"]["email"] == settings.DEMO_ACCOUNT_EMAIL
    user = User.objects.get(email=settings.DEMO_ACCOUNT_EMAIL)
    assert not user.has_usable_password()  # reachable only through the demo login
    portfolio = Portfolio.objects.get(owner=user)
    assert (
        portfolio.positions.count() == 8
        and portfolio.cash > 0
        and portfolio.profile_version.risk_tolerance == "moderate"
    )
    # a read-only demo cannot talk to Sofia, so it arrives with seeded conversations
    # (four per UI language)
    sessions = list(user.chat_sessions.order_by("created_at"))
    assert len(sessions) == 8
    first = list(sessions[0].messages.all())
    assert [m.role for m in first] == ["user", "assistant"]
    assert first[1].blocks[0]["type"] == "text" and first[1].model == "demo-seed"
    assert any(b["type"] == "position_list" for b in first[1].blocks)
    # a second visitor gets the very same account: nothing new is created
    again = api_client.post(reverse("users:demo-login"))
    assert again.status_code == 200 and again.data["user"]["email"] == user.email
    assert User.objects.filter(is_demo=True).count() == 1 and user.portfolios.count() == 1


def test_profile_flow(api_client):
    user = User.objects.create_user(email="p@x.y", password="secret123")
    api_client.force_authenticate(user)
    assert api_client.get(reverse("users:profile")).status_code == 404
    questionnaire = api_client.get(reverse("users:questionnaire")).data
    assert questionnaire["version"] == "2.0" and len(questionnaire["blocks"]) == 6
    preview = api_client.post(
        reverse("users:profile-preview"), {"answers": DEMO_ANSWERS}, format="json"
    )
    assert preview.status_code == 200 and preview.data["band"] == "balanced"
    assert preview.data["missing"] == [] and preview.data["flags"] == []
    # partial answers are fine for a preview (the wizard asks after every block)
    partial = api_client.post(
        reverse("users:profile-preview"), {"answers": {"experience": "none"}}, format="json"
    )
    assert partial.status_code == 200 and partial.data["missing"]
    created = api_client.post(reverse("users:profile"), {"answers": DEMO_ANSWERS}, format="json")
    assert (
        created.status_code == 201 and created.data["version"] == 1 and created.data["explanation"]
    )
    assert created.data["knowledge_score"] > 0 and created.data["overrides"] == {}
    bad = api_client.post(
        reverse("users:profile"), {"answers": {"experience": "none"}}, format="json"
    )
    assert bad.status_code == 400 and "error" in bad.data
    versions = api_client.get(reverse("users:profile-versions")).data
    assert len(versions) == 1 and versions[0]["changes"] == []


def test_profile_blocking_flag_requires_acceptance(api_client):
    user = User.objects.create_user(email="s@x.y", password="secret123")
    api_client.force_authenticate(user)
    short = {**DEMO_ANSWERS, "horizon": "1"}
    refused = api_client.post(reverse("users:profile"), {"answers": short}, format="json")
    assert refused.status_code == 400 and refused.data["code"] == "flags_pending"
    assert refused.data["flags"][0]["code"] == "short_horizon_equities"
    ok = api_client.post(
        reverse("users:profile"),
        {"answers": short, "accepted_flags": ["short_horizon_equities"]},
        format="json",
    )
    assert ok.status_code == 201
    assert ok.data["consistency_flags"][0]["accepted"] is True


def test_profile_draft_lifecycle(api_client):
    user = User.objects.create_user(email="d@x.y", password="secret123")
    api_client.force_authenticate(user)
    assert api_client.get(reverse("users:profile-draft")).status_code == 204
    saved = api_client.put(
        reverse("users:profile-draft"),
        {"answers": {"experience": "basic"}, "block": "capacity"},
        format="json",
    )
    assert saved.status_code == 200
    draft = api_client.get(reverse("users:profile-draft")).data
    assert draft["answers"] == {"experience": "basic"} and draft["block"] == "capacity"
    # submitting a profile clears the draft
    api_client.post(reverse("users:profile"), {"answers": DEMO_ANSWERS}, format="json")
    assert api_client.get(reverse("users:profile-draft")).status_code == 204


def test_questionnaire_dynamic_options_carry_counts(api_client):
    InstrumentFactory(ticker="MO", sector="Consumer Defensive", industry="Tobacco", is_tracked=True)
    InstrumentFactory(
        ticker="XOM", sector="Energy", industry="Oil & Gas Integrated", is_tracked=True
    )
    user = User.objects.create_user(email="q@x.y", password="secret123")
    api_client.force_authenticate(user)
    blocks = api_client.get(reverse("users:questionnaire")).data["blocks"]
    constraints = next(b for b in blocks if b["key"] == "constraints")
    items = {i["key"]: i for i in constraints["items"]}
    sectors = {o["value"]: o["count"] for o in items["excluded_sectors"]["options"]}
    assert sectors["Energy"] == 1 and sectors["Consumer Defensive"] == 1
    industries = {o["value"]: o["count"] for o in items["excluded_industries"]["options"]}
    assert industries == {"tobacco": 1, "oil_gas": 1}
