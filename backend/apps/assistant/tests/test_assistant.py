from datetime import UTC, date, datetime
from decimal import Decimal

import pytest
from django.urls import reverse

from apps.analysis.tests.factories import EvidenceFactory, InvestmentViewFactory
from apps.assistant.models import ChatMessage
from apps.assistant.services import ChatService, ContextBuilder
from apps.market.tests.factories import InstrumentFactory, PriceBarFactory
from apps.portfolios.services import TransactionService
from apps.portfolios.tests.factories import PortfolioFactory
from apps.users.services import ProfileService
from apps.users.use_cases.create_demo_user import DEMO_ANSWERS
from finradar_core.pipeline.llm import ChatResult, ChatUsage

pytestmark = pytest.mark.django_db


class FakeChat:
    def __init__(self, text):
        self.text = text
        self.prompts = []

    def complete(self, **kwargs):
        self.prompts.append(kwargs)
        return ChatResult(text=self.text, finish_reason="stop", usage=ChatUsage(100, 20))


@pytest.fixture
def portfolio():
    portfolio = PortfolioFactory(owner__display_name="Олексій Іванов")
    ProfileService().create_version(portfolio.owner, DEMO_ANSWERS)
    nvda = InstrumentFactory(ticker="NVDA", name="NVIDIA", sector="Technology")
    ledger = TransactionService()
    ledger.record(
        portfolio,
        kind="deposit",
        executed_at=datetime(2026, 8, 1, tzinfo=UTC),
        amount=Decimal("10000"),
    )
    ledger.record(
        portfolio,
        kind="buy",
        executed_at=datetime(2026, 8, 1, tzinfo=UTC),
        instrument=nvda,
        quantity=Decimal("10"),
        price=Decimal("100"),
    )
    PriceBarFactory(instrument=nvda, date=date(2026, 9, 1), close=Decimal("150"))
    view = InvestmentViewFactory(
        instrument=nvda,
        view_bps=150,
        confidence="high",
        reasoning="Data center demand is strong.",
        available_at=datetime(2026, 8, 8, tzinfo=UTC),
    )
    EvidenceFactory(
        view=view, position=0, quote="Data Center revenue was $89.0 billion", grounded=True
    )
    EvidenceFactory(view=view, position=1, quote="made up", grounded=False, method="none")
    portfolio.refresh_from_db()
    return portfolio, view


def test_context_has_no_pii_and_only_grounded_quotes(portfolio):
    portfolio, view = portfolio
    context = ContextBuilder().build(portfolio, portfolio.owner, date(2026, 9, 1))
    assert "Олексій" not in context.text and portfolio.owner.email not in context.text
    assert "10000" not in context.text and "9000" not in context.text  # no absolute balances
    assert (
        "NVDA" in context.text
        and f"[view:{view.id}]" in context.text
        and f"[quote:{view.id}#0]" in context.text
    )
    assert "made up" not in context.text
    assert "moderate" in context.text and "50" in context.text  # profile and +50 % pnl


def test_ask_resolves_citations_and_stores_messages(portfolio):
    portfolio, view = portfolio
    chat = FakeChat(
        f"Вага NVIDIA зросла завдяки позитивному погляду [view:{view.id}] і цитаті [quote:{view.id}#0]. Ще раз [view:{view.id}] і вигадка [view:00000000-0000-0000-0000-000000000000]."
    )
    service = ChatService(client=chat, model="fake")
    session = ChatService.get_or_create_session(portfolio.owner, portfolio, date(2026, 9, 1))
    message, error = service.ask(session, "Чому NVDA має таку вагу?")
    assert error == "" and message.role == "assistant"
    assert (
        message.text
        == "Вага NVIDIA зросла завдяки позитивному погляду [1] і цитаті [2]. Ще раз [1] і вигадка ."
    )
    assert [c["position"] for c in message.citations] == [None, 0]
    assert (
        message.citations[1]["quote"].startswith("Data Center")
        and message.citations[0]["ticker"] == "NVDA"
    )
    assert session.messages.count() == 2
    assert "USER QUESTION: Чому NVDA" in chat.prompts[0]["user"]
    assert chat.prompts[0]["system"].startswith("You are Sofia")


def test_trailing_sources_list_is_stripped(portfolio):
    portfolio, view = portfolio
    chat = FakeChat(
        f"Відповідь [view:{view.id}].\n\nДжерела:\n- [view:{view.id}]\n- [quote:{view.id}#0]"
    )
    session = ChatService.get_or_create_session(portfolio.owner, portfolio)
    message, _ = ChatService(client=chat, model="fake").ask(session, "?")
    assert message.text == "Відповідь [1]." and len(message.citations) == 2


def test_ask_reports_provider_failure(portfolio):
    portfolio, _ = portfolio

    class Boom:
        def complete(self, **kwargs):
            raise RuntimeError("down")

    session = ChatService.get_or_create_session(portfolio.owner, portfolio)
    message, error = ChatService(client=Boom(), model="fake").ask(session, "?")
    assert message is None and "unavailable" in error
    assert ChatMessage.objects.filter(role="user").count() == 1


def test_api_session_and_messages(api_client, portfolio, monkeypatch):
    portfolio, view = portfolio
    api_client.force_authenticate(portfolio.owner)
    from apps.assistant import views as assistant_views

    class FakeService(ChatService):
        def __init__(self):
            super().__init__(client=FakeChat(f"Відповідь [view:{view.id}]"), model="fake")

    monkeypatch.setattr(assistant_views, "ChatService", FakeService)
    session = api_client.post(
        reverse("assistant:session"), {"portfolio_id": str(portfolio.id)}, format="json"
    ).data
    again = api_client.post(
        reverse("assistant:session"), {"portfolio_id": str(portfolio.id)}, format="json"
    ).data
    assert session["id"] == again["id"] and session["title"] == ""
    reply = api_client.post(
        reverse("assistant:messages", args=[session["id"]]), {"text": "Чому?"}, format="json"
    )
    assert (
        reply.status_code == 201
        and reply.data["citations"][0]["ticker"] == "NVDA"
        and reply.data["text"] == "Відповідь [1]"
    )
    assert len(api_client.get(reverse("assistant:messages", args=[session["id"]])).data) == 2
    assert api_client.get(reverse("assistant:session")).data[0]["title"] == "Чому?"
    other = PortfolioFactory()
    assert (
        api_client.post(
            reverse("assistant:session"), {"portfolio_id": str(other.id)}, format="json"
        ).status_code
        == 404
    )


@pytest.mark.django_db
def test_session_list_new_clear_and_delete(api_client):
    portfolio = PortfolioFactory()
    api_client.force_authenticate(portfolio.owner)
    first = api_client.post(
        reverse("assistant:session"), {"portfolio_id": str(portfolio.id)}, format="json"
    ).data
    fresh = api_client.post(
        reverse("assistant:session"),
        {"portfolio_id": str(portfolio.id), "new": True},
        format="json",
    ).data
    assert fresh["id"] != first["id"] and fresh["title"] == ""
    listed = api_client.get(reverse("assistant:session"), {"portfolio": str(portfolio.id)}).data
    assert {s["id"] for s in listed} == {first["id"], fresh["id"]}
    assert listed[0]["message_count"] == 0 and listed[0]["portfolio_name"] == portfolio.name
    ChatMessage.objects.create(session_id=fresh["id"], role="user", text="hello")
    assert api_client.delete(reverse("assistant:messages", args=[fresh["id"]])).status_code == 204
    assert ChatMessage.objects.filter(session_id=fresh["id"]).count() == 0
    assert (
        api_client.delete(reverse("assistant:session-detail", args=[fresh["id"]])).status_code
        == 204
    )
    from apps.assistant.models import ChatSession

    assert not ChatSession.objects.filter(id=fresh["id"]).exists()
