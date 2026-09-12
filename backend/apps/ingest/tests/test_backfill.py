"""Backfill: planning, step execution, bookkeeping, point-in-time stamping and the admin."""

from datetime import date, timedelta

import pytest
from django.urls import reverse
from django.utils import timezone

from apps.ingest import tasks
from apps.ingest.models import BackfillPart, BackfillRun, BackfillStep
from apps.ingest.services import BackfillService, StepOutcome
from apps.market.models import Filing, PriceBar
from apps.market.tests.factories import InstrumentFactory
from apps.market.tests.fakes import FakeFMP
from apps.users.models import User
from finradar_core.data import FMPRateLimitedError

pytestmark = pytest.mark.django_db

MDA = (
    "\nItem 2. Management's Discussion and Analysis\n"
    + "Sales grew strongly in the quarter. " * 120
    + "\nItem 3. Quantitative"
)
DOC_URL = "https://www.sec.gov/Archives/edgar/data/91142/000009114226000010/aos-20260630.htm"
FILING_ROW = {
    "symbol": "AOS",
    "cik": "0000091142",
    "filingDate": "2026-04-30 00:00:00",
    "acceptedDate": "2026-04-30 11:04:35",
    "formType": "10-Q",
    "link": "https://www.sec.gov/Archives/edgar/data/91142/000009114226000010/0000091142-26-000010-index.htm",
    "finalLink": DOC_URL,
}


def _run(**overrides) -> BackfillRun:
    fields = {
        "period_start": date(2026, 3, 1),
        "period_end": date(2026, 9, 1),
        "parts": [BackfillPart.PRICES, BackfillPart.FILINGS],
    }
    fields.update(overrides)
    return BackfillRun.objects.create(**fields)


def _fake(monkeypatch, **kwargs) -> FakeFMP:
    client = FakeFMP(**kwargs)
    monkeypatch.setattr(BackfillService, "_client", staticmethod(lambda: client))
    return client


# --- planning --------------------------------------------------------------------------


def test_plan_creates_one_step_per_instrument_and_part_plus_market_wide():
    InstrumentFactory(ticker="AAA")
    InstrumentFactory(ticker="BBB")
    InstrumentFactory(ticker="ETF", is_etf=True)
    InstrumentFactory(ticker="OFF", is_tracked=False)
    run = _run(parts=[BackfillPart.PRICES, BackfillPart.FILINGS, BackfillPart.MACRO])

    steps = BackfillService().plan(run)

    kinds = sorted((s.kind, s.instrument.ticker if s.instrument else None) for s in steps)
    assert kinds == [
        ("filings", "AAA"),
        ("filings", "BBB"),
        ("macro", None),
        ("prices", "AAA"),
        ("prices", "BBB"),
        ("prices", "ETF"),
    ]
    run.refresh_from_db()
    assert run.status == BackfillRun.Status.RUNNING
    assert run.steps_total == 6 and run.started_at is not None


def test_plan_respects_ticker_filter_and_is_idempotent():
    InstrumentFactory(ticker="AAA")
    InstrumentFactory(ticker="BBB")
    run = _run(parts=[BackfillPart.PRICES], tickers=["bbb"])
    first = BackfillService().plan(run)
    second = BackfillService().plan(run)
    assert [s.instrument.ticker for s in first] == ["BBB"]
    assert [s.id for s in second] == [s.id for s in first]


# --- execution ------------------------------------------------------------------------


def test_prices_step_loads_bars_from_period_start_with_overlap(monkeypatch):
    instrument = InstrumentFactory(ticker="AAA")
    client = _fake(
        monkeypatch,
        prices={"AAA": [{"date": "2026-03-02", "close": 10.0, "volume": 1}]},
    )
    run = _run(parts=[BackfillPart.PRICES])
    (step,) = BackfillService().plan(run)

    outcome = BackfillService().execute(step)

    assert outcome.error == ""
    assert PriceBar.objects.filter(instrument=instrument).count() == 1
    assert client.calls[0][2] == (run.period_start - timedelta(days=5)).isoformat()


def test_filings_step_stamps_available_at_with_the_backfill_moment_not_acceptance(
    monkeypatch,
):
    InstrumentFactory(ticker="AOS", cik="0000091142")
    _fake(monkeypatch, filings={"AOS": [FILING_ROW]}, html={DOC_URL: f"<html>{MDA}</html>"})
    run = _run(parts=[BackfillPart.FILINGS])
    (step,) = BackfillService().plan(run)

    outcome = BackfillService().execute(step)

    filing = Filing.objects.get()
    assert outcome.result["discovered"] == 1 and outcome.result["parsed"] == 1
    assert filing.status == Filing.Status.PARSED
    assert filing.published_at.date() == date(2026, 4, 30)  # what the SEC says
    assert filing.available_at == run.started_at  # what *we* could have seen
    assert filing.backfilled_at == run.started_at
    # The LLM stage is a step of its own, added on the fly.
    run.refresh_from_db()
    view_step = run.steps.get(kind=BackfillStep.Kind.VIEW)
    assert view_step.filing_id == filing.id and run.steps_total == 2


def test_view_step_reports_transient_llm_errors(monkeypatch):
    InstrumentFactory(ticker="AOS", cik="0000091142")
    run = _run(parts=[BackfillPart.FILINGS])
    filing = Filing.objects.create(
        instrument=InstrumentFactory(ticker="AOS"),
        form="10-Q",
        filing_date=date(2026, 4, 30),
        document_url=DOC_URL,
        status=Filing.Status.PARSED,
        source="fmp",
        available_at=timezone.now(),
    )
    step = BackfillStep.objects.create(run=run, kind=BackfillStep.Kind.VIEW, filing=filing)
    monkeypatch.setattr(
        "apps.ingest.services.backfill_service.ViewService.generate_for_filing",
        lambda self, f, g: (None, "RateLimitError: 429"),
    )
    monkeypatch.setattr("apps.ingest.services.backfill_service.get_generator", lambda: None)

    outcome = BackfillService().execute(step)

    assert outcome.error.startswith("RateLimitError") and outcome.transient


# --- bookkeeping ----------------------------------------------------------------------


def test_run_finishes_done_when_every_step_succeeds():
    run = _run()
    run.steps_total, run.status = 2, BackfillRun.Status.RUNNING
    run.save()
    a = BackfillStep.objects.create(run=run, kind="prices")
    b = BackfillStep.objects.create(run=run, kind="macro")

    BackfillService.record(a, BackfillStep.Status.DONE, StepOutcome(result={"n": 1}))
    run.refresh_from_db()
    assert run.status == BackfillRun.Status.RUNNING and run.steps_done == 1

    BackfillService.record(b, BackfillStep.Status.DONE, StepOutcome())
    run.refresh_from_db()
    assert run.status == BackfillRun.Status.DONE and run.finished_at is not None


def test_run_finishes_with_errors_and_retry_requeues_failed_steps():
    run = _run()
    run.steps_total, run.status = 1, BackfillRun.Status.RUNNING
    run.save()
    step = BackfillStep.objects.create(run=run, kind="prices")
    BackfillService.record(step, BackfillStep.Status.FAILED, StepOutcome(error="boom"))
    run.refresh_from_db()
    assert run.status == BackfillRun.Status.DONE_WITH_ERRORS and run.steps_failed == 1

    reset = BackfillService().reset_failed(run)
    run.refresh_from_db()
    step.refresh_from_db()
    assert [s.id for s in reset] == [step.id]
    assert step.status == BackfillStep.Status.PENDING and step.error == ""
    assert run.status == BackfillRun.Status.RUNNING and run.steps_failed == 0


def test_cancel_skips_pending_steps_and_closes_the_run():
    run = _run()
    run.steps_total, run.status = 2, BackfillRun.Status.RUNNING
    run.save()
    BackfillStep.objects.create(run=run, kind="prices")
    BackfillStep.objects.create(run=run, kind="macro", status=BackfillStep.Status.RUNNING)

    assert BackfillService().cancel(run) == 1
    run.refresh_from_db()
    assert run.status == BackfillRun.Status.CANCELLED and run.steps_skipped == 1
    assert run.steps.filter(status=BackfillStep.Status.SKIPPED).count() == 1


# --- tasks ----------------------------------------------------------------------------


def test_run_backfill_task_plans_and_queues_steps(monkeypatch):
    InstrumentFactory(ticker="AAA")
    run = _run(parts=[BackfillPart.PRICES])
    queued: list[str] = []
    monkeypatch.setattr(tasks.run_backfill_step, "delay", lambda step_id: queued.append(step_id))

    assert tasks.run_backfill(str(run.id)) == 1
    assert queued == [str(run.steps.get().id)]


def test_step_task_records_outcome_and_skips_when_run_cancelled(monkeypatch):
    InstrumentFactory(ticker="AAA")
    _fake(monkeypatch, prices={"AAA": [{"date": "2026-03-02", "close": 10.0, "volume": 1}]})
    run = _run(parts=[BackfillPart.PRICES])
    (step,) = BackfillService().plan(run)

    assert tasks.run_backfill_step(str(step.id)) == "done"
    step.refresh_from_db()
    run.refresh_from_db()
    assert step.attempts == 1 and step.log.startswith("prices since")
    assert run.status == BackfillRun.Status.DONE

    other = _run(parts=[BackfillPart.PRICES], status=BackfillRun.Status.CANCELLED)
    pending = BackfillStep.objects.create(run=other, kind="prices")
    assert tasks.run_backfill_step(str(pending.id)) == "skipped"
    pending.refresh_from_db()
    assert pending.status == BackfillStep.Status.SKIPPED


def test_step_task_retries_provider_rate_limits_then_fails(monkeypatch):
    InstrumentFactory(ticker="AAA")
    run = _run(parts=[BackfillPart.PRICES])
    (step,) = BackfillService().plan(run)

    def rate_limited(self, s):
        raise FMPRateLimitedError("rate limited", "/prices", 429)

    monkeypatch.setattr(BackfillService, "execute", rate_limited)
    # Eager mode re-raises the retry: the step must be marked as retrying, then failed.
    with pytest.raises(Exception):  # noqa: B017 - celery.exceptions.Retry under eager execution
        tasks.run_backfill_step.apply(args=[str(step.id)]).get()
    step.refresh_from_db()
    assert step.status in (BackfillStep.Status.RETRYING, BackfillStep.Status.FAILED)
    assert "FMPRateLimitedError" in step.error


# --- admin ----------------------------------------------------------------------------


@pytest.fixture
def staff_client(client):
    user = User.objects.create_superuser(email="ops@example.com", password="secret123")
    client.force_login(user)
    return client


def test_admin_creates_run_with_parts_and_tickers(staff_client):
    response = staff_client.post(
        reverse("admin:ingest_backfillrun_add"),
        {
            "period_start": "2026-03-01",
            "period_end": "2026-09-01",
            "parts": ["prices", "filings"],
            "tickers": "aapl, msft",
            "note": "",
            "steps-TOTAL_FORMS": "0",
            "steps-INITIAL_FORMS": "0",
        },
    )
    assert response.status_code == 302, response.content[:500]
    run = BackfillRun.objects.get()
    assert run.parts == ["prices", "filings"] and run.tickers == ["AAPL", "MSFT"]
    assert run.created_by.email == "ops@example.com"


def test_admin_start_queues_run_and_progress_endpoint_reports(
    staff_client, monkeypatch, django_capture_on_commit_callbacks
):
    run = _run()
    queued: list[str] = []
    monkeypatch.setattr(tasks.run_backfill, "delay", lambda run_id: queued.append(run_id))

    with django_capture_on_commit_callbacks(execute=True):
        response = staff_client.post(reverse("admin:ingest_backfillrun_start", args=[run.pk]))
    assert response.status_code == 302 and queued == [str(run.pk)]

    page = staff_client.get(reverse("admin:ingest_backfillrun_change", args=[run.pk]))
    assert page.status_code == 200 and b"backfill-progress" in page.content

    progress = staff_client.get(reverse("admin:ingest_backfillrun_progress", args=[run.pk]))
    body = progress.json()
    assert body["status"] == "pending" and body["percent"] == 0 and body["recent"] == []


def test_admin_actions_require_post(staff_client):
    run = _run()
    response = staff_client.get(reverse("admin:ingest_backfillrun_cancel", args=[run.pk]))
    assert response.status_code == 302
    run.refresh_from_db()
    assert run.status == BackfillRun.Status.PENDING
