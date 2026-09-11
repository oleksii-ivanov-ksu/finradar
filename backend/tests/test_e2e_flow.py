"""End-to-end API scenario (the dissertation's flows F1 + F2) with a fake LLM:
demo login → profile → prices/views → proposal → accept → report → Sofia → research log."""

import json
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal

import numpy as np
import pytest
from django.urls import reverse

from apps.analysis.tests.factories import EvidenceFactory, InvestmentViewFactory
from apps.assistant import views as assistant_views
from apps.assistant.services import ChatService
from apps.market.models import PriceBar
from apps.market.tests.factories import InstrumentFactory
from apps.portfolios.models import ProposalVersion
from apps.portfolios.services import ProposalService
from finradar_core.pipeline.llm import ChatResult, ChatUsage

pytestmark = pytest.mark.django_db

DEMO_TICKERS = ["NVDA", "MSFT", "AAPL", "JPM", "JNJ", "XOM", "PG", "CAT"]


def _seed_prices(instruments, days=300):
    rng = np.random.default_rng(7)
    end = date.today()
    rows = []
    for k, instrument in enumerate(instruments):
        level, d = 100.0 + 50 * k, end - timedelta(days=int(days * 1.5))
        while d <= end:
            if d.weekday() < 5:
                level *= 1 + rng.normal(0.0004, 0.012)
                rows.append(
                    PriceBar(
                        instrument=instrument,
                        date=d,
                        close=Decimal(f"{level:.4f}"),
                        source="fmp",
                        retrieved_at=datetime.now(UTC),
                    )
                )
            d += timedelta(days=1)
    PriceBar.objects.bulk_create(rows)


class FakeChat:
    def __init__(self):
        self.view_ids = []

    def complete(self, **kwargs):
        marker = f"[view:{self.view_ids[0]}]" if self.view_ids else ""
        return ChatResult(
            text=f"Коротко: NVDA має найбільшу частку через сильний погляд {marker}.",
            finish_reason="stop",
            usage=ChatUsage(10, 5),
        )


def test_full_investor_flow(api_client, monkeypatch):
    instruments = [
        InstrumentFactory(
            ticker=t, sector="Technology" if t in ("NVDA", "MSFT", "AAPL") else "Other"
        )
        for t in DEMO_TICKERS
    ]
    _seed_prices(instruments)
    from apps.market import tasks as market_tasks

    monkeypatch.setattr(market_tasks.activate_instrument, "delay", lambda *a: None)
    nvda_view = InvestmentViewFactory(
        instrument=instruments[0],
        view_bps=150,
        confidence="high",
        filing_date=date.today() - timedelta(days=10),
        view_date=date.today() - timedelta(days=9),
        available_at=datetime.now(UTC) - timedelta(days=9),
    )
    EvidenceFactory(view=nvda_view, position=0, quote="Data Center revenue was $89.0 billion")
    chat = FakeChat()
    chat.view_ids.append(str(nvda_view.id))

    class FakeService(ChatService):
        def __init__(self):
            super().__init__(client=chat, model="fake")

    monkeypatch.setattr(assistant_views, "ChatService", FakeService)

    # F1: demo login gives a profile and a seeded portfolio
    auth = api_client.post(reverse("users:demo-login")).data
    api_client.credentials(HTTP_AUTHORIZATION=f"Bearer {auth['access']}")
    portfolio = api_client.get(reverse("portfolios:portfolio-list")).data[0]
    assert portfolio["profile_label"] == "помірний"
    valuation = api_client.get(
        reverse("portfolios:portfolio-valuation", args=[portfolio["id"]])
    ).data
    assert valuation["complete"] and len(valuation["positions"]) == 8

    # the screener shows the NVDA signal
    signals = api_client.get(reverse("analysis:signal-list")).data
    assert [s["ticker"] for s in signals] == ["NVDA"]

    # F2: proposal (computed synchronously here), then accepted — no trades created
    from apps.portfolios import tasks as portfolio_tasks

    monkeypatch.setattr(portfolio_tasks.compute_proposal, "delay", lambda pid: None)
    created = api_client.post(
        reverse("portfolios:proposal-list", args=[portfolio["id"]]),
        {"tilt_strength": 1.0},
        format="json",
    )
    assert created.status_code == 202
    proposal = ProposalVersion.objects.get(id=created.data["id"])
    ok, error = ProposalService().compute(proposal)
    assert ok, error
    detail = api_client.get(
        reverse("portfolios:proposal-detail", args=[portfolio["id"], proposal.id])
    ).data
    assert detail["status"] == "ready" and detail["target_weights"]["NVDA"] == max(
        detail["target_weights"].values()
    )
    by_ticker = {r["ticker"]: r for r in detail["reasons"]}
    assert by_ticker["NVDA"]["status"] == "used" and by_ticker["NVDA"]["view_id"] == str(
        nvda_view.id
    )
    accepted = api_client.post(
        reverse("portfolios:proposal-decide", args=[portfolio["id"], proposal.id]),
        {"action": "accept"},
        format="json",
    )
    assert accepted.status_code == 201 and accepted.data["is_active"]
    assert (
        len(
            api_client.get(
                reverse("portfolios:portfolio-transactions", args=[portfolio["id"]])
            ).data
        )
        == 9
    )  # deposit + 8 buys, unchanged

    # the report traces weight -> view -> grounded quote
    report = api_client.get(reverse("portfolios:portfolio-report", args=[portfolio["id"]])).data
    nvda = next(p for p in report["positions"] if p["ticker"] == "NVDA")
    assert nvda["target_weight"] == detail["target_weights"]["NVDA"] and nvda["view"]["evidence"][
        0
    ]["quote"].startswith("Data Center")

    # Sofia explains with a resolved citation and never changes the portfolio
    session = api_client.post(
        reverse("assistant:session"), {"portfolio_id": portfolio["id"]}, format="json"
    ).data
    reply = api_client.post(
        reverse("assistant:messages", args=[session["id"]]),
        {"text": "Чому NVDA має таку вагу?"},
        format="json",
    ).data
    assert reply["citations"][0]["ticker"] == "NVDA" and "[1]" in reply["text"]

    # research events are stored only after consent
    assert (
        api_client.post(
            reverse("research:events"), {"events": [{"action": "proposal.accepted"}]}, format="json"
        ).data["stored"]
        == 0
    )
    api_client.patch(reverse("users:me"), {"research_consent": True}, format="json")
    assert (
        api_client.post(
            reverse("research:events"), {"events": [{"action": "proposal.accepted"}]}, format="json"
        ).data["stored"]
        == 1
    )
    assert json.dumps(report)  # serialisable end to end
