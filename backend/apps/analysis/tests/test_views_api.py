from datetime import UTC, datetime

import pytest
from django.urls import reverse

from apps.analysis import tasks
from apps.analysis.tests.factories import EvidenceFactory, InvestmentViewFactory
from apps.market.models import Filing
from apps.market.tests.factories import FilingFactory, InstrumentFactory
from apps.users.models import User

pytestmark = pytest.mark.django_db


@pytest.fixture
def auth_client(api_client):
    api_client.force_authenticate(User.objects.create_user(email="u@x.y", password="p"))
    return api_client


def test_signals_timeline_and_detail(auth_client):
    instrument = InstrumentFactory(ticker="AOS")
    view = InvestmentViewFactory(
        instrument=instrument, available_at=datetime(2026, 8, 7, 20, tzinfo=UTC)
    )
    EvidenceFactory(view=view)
    InvestmentViewFactory(instrument=InstrumentFactory(ticker="UNT", is_tracked=False))

    signals = auth_client.get(reverse("analysis:signal-list")).data
    assert [s["ticker"] for s in signals] == ["AOS"] and signals[0]["view_bps"] == 85
    assert auth_client.get(reverse("analysis:signal-list"), {"as_of": "2026-08-01"}).data == []

    timeline = auth_client.get(reverse("analysis:instrument-views", args=["aos"])).data
    assert len(timeline) == 1 and timeline[0]["edgar_url"].endswith("index.htm")

    detail = auth_client.get(reverse("analysis:view-detail", args=[view.id])).data
    assert detail["evidence"][0]["grounded"] is True and detail["reasoning"]


def test_generate_endpoint_is_idempotent_and_queues(auth_client, monkeypatch):
    instrument = InstrumentFactory(ticker="AOS")
    FilingFactory(instrument=instrument, status=Filing.Status.PARSED)
    queued = []

    class FakeResult:
        id = "task-1"

    monkeypatch.setattr(
        tasks.generate_view_for_filing, "delay", lambda *a: queued.append(a) or FakeResult()
    )
    url = reverse("analysis:instrument-generate", args=["AOS"])
    first = auth_client.post(url, HTTP_IDEMPOTENCY_KEY="abc")
    second = auth_client.post(url, HTTP_IDEMPOTENCY_KEY="abc")
    assert first.status_code == 202 and first.data["status"] == "queued"
    assert second.data == first.data and len(queued) == 1


def test_generate_endpoint_without_parsed_filing(auth_client):
    InstrumentFactory(ticker="AOS")
    assert (
        auth_client.post(reverse("analysis:instrument-generate", args=["AOS"])).status_code == 409
    )


def test_filing_parsed_signal_queues_generation(monkeypatch, django_capture_on_commit_callbacks):
    filing = FilingFactory(instrument=InstrumentFactory(ticker="AOS"))
    queued = []
    monkeypatch.setattr(tasks.generate_view_for_filing, "delay", lambda *a: queued.append(a))
    from apps.market.tasks import filing_parsed

    with django_capture_on_commit_callbacks(execute=True):
        filing_parsed.send(sender=Filing, filing=filing)
    assert queued == [(str(filing.id),)]
