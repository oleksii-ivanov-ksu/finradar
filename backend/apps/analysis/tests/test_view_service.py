import json
from datetime import UTC, datetime

import pytest
from django.core.files.base import ContentFile
from django.core.files.storage import default_storage

from apps.analysis.models import Evidence, InvestmentView, MethodRun
from apps.analysis.services import ViewService
from apps.analysis.services.corpus_importer import CorpusViewImporter
from apps.analysis.tests.factories import InvestmentViewFactory
from apps.market.models import DataSource, Filing
from apps.market.tests.factories import FilingFactory, InstrumentFactory
from finradar_core.pipeline import SingleStageGenerator
from finradar_core.pipeline.llm import ChatResult, ChatUsage

pytestmark = pytest.mark.django_db

MDA = (
    "\nItem 2. Management's Discussion and Analysis\n"
    + "We are raising our earnings guidance for the full year. Demand remains strong. " * 60
    + "\nItem 3. Quantitative"
)


class FakeChat:
    def __init__(self, payload):
        self.payload = payload
        self.calls = 0

    def complete(self, **kwargs):
        self.calls += 1
        return ChatResult(
            text=json.dumps(self.payload), finish_reason="stop", usage=ChatUsage(500, 60)
        )


def _parsed_filing(ticker="AOS"):
    instrument = InstrumentFactory(ticker=ticker)
    filing = FilingFactory(
        instrument=instrument,
        status=Filing.Status.PARSED,
        storage_key=f"filings/{ticker}/10-Q_2026-08-07.html",
        sections_found=["mda"],
    )
    default_storage.save(
        filing.storage_key, ContentFile(f"<html><body>{MDA}</body></html>".encode())
    )
    return filing


def test_generate_view_stores_view_evidence_and_run():
    filing = _parsed_filing()
    chat = FakeChat(
        {
            "view_bps": 120,
            "confidence": "high",
            "reasoning": "Guidance raised, demand strong.",
            "supporting_quotes": ["raising our earnings guidance", "we will lose every customer"],
        }
    )
    view, error = ViewService().generate_for_filing(
        filing, SingleStageGenerator(chat, model="fake")
    )

    assert error == "" and view.view_bps == 120 and view.available_at == filing.available_at
    assert view.grounding["grounded"] == 1 and view.grounding["dropped"] == 1
    evidence = list(view.evidence.order_by("position"))
    assert [e.grounded for e in evidence] == [True, False]
    run = view.run
    assert run.status == MethodRun.Status.READY and run.input_tokens == 500 and run.prompt_hash

    again, error = ViewService().generate_for_filing(
        filing, SingleStageGenerator(chat, model="fake")
    )
    assert error == "exists" and again.id == view.id and chat.calls == 1


def test_generate_view_records_failure_on_run():
    filing = _parsed_filing()

    class Boom:
        def complete(self, **kwargs):
            raise RuntimeError("provider down")

    view, error = ViewService().generate_for_filing(
        filing, SingleStageGenerator(Boom(), model="fake")
    )
    assert view is None and "provider down" in error
    assert MethodRun.objects.get().status == MethodRun.Status.FAILED


def test_latest_per_instrument_is_point_in_time():
    instrument = InstrumentFactory(ticker="AOS")
    old = InvestmentViewFactory(
        instrument=instrument,
        filing_date="2026-05-01",
        view_date="2026-05-02",
        view_bps=10,
        available_at=datetime(2026, 5, 1, 20, tzinfo=UTC),
    )
    InvestmentViewFactory(
        instrument=instrument,
        filing_date="2026-08-07",
        view_date="2026-08-08",
        view_bps=90,
        available_at=datetime(2026, 8, 7, 20, tzinfo=UTC),
    )
    latest = ViewService.latest_per_instrument([instrument])
    assert [v.view_bps for v in latest] == [90]
    historical = ViewService.latest_per_instrument(
        [instrument], as_of=datetime(2026, 8, 1, tzinfo=UTC)
    )
    assert [v.id for v in historical] == [old.id]


def test_corpus_import_regrounds_quotes_against_stored_filing(tmp_path):
    filing = _parsed_filing("AOS")
    filing.filing_date = "2012-11-06"
    filing.save()
    folder = tmp_path / "AOS"
    folder.mkdir()
    (folder / "view_2012-11-06_Q3_2012.json").write_text(
        json.dumps(
            {
                "ticker": "AOS",
                "view_date": "2012-11-07",
                "fiscal_period": "Q3_2012",
                "filing_type": "10-Q",
                "filing_date": "2012-11-06",
                "view_bps": 100,
                "confidence": "high",
                "reasoning": "r",
                "supporting_quotes": ["raising our earnings guidance", "made up quote"],
                "grounding": {"total_quotes": 2, "grounded": 2, "dropped": 0, "threshold": 90.0},
                "eps_surprise_pct": 25.0,
            }
        )
    )
    importer = CorpusViewImporter(tmp_path)
    assert importer.import_instrument(filing.instrument) == 1
    assert importer.import_instrument(filing.instrument) == 0
    view = InvestmentView.objects.get(source=DataSource.RESEARCH_CORPUS)
    assert (
        view.filing_id == filing.id
        and view.grounding["grounded"] == 1
        and view.grounding["regrounded"]
    )
    assert Evidence.objects.filter(view=view, method=Evidence.Method.NONE).count() == 1


def test_corpus_import_without_filing_marks_evidence_unverified(tmp_path):
    instrument = InstrumentFactory(ticker="ZZZ")
    folder = tmp_path / "ZZZ"
    folder.mkdir()
    (folder / "view_2010-01-01_FY_2009.json").write_text(
        json.dumps(
            {
                "ticker": "ZZZ",
                "view_date": "2010-01-02",
                "filing_type": "10-K",
                "filing_date": "2010-01-01",
                "view_bps": -50,
                "confidence": "low",
                "reasoning": "r",
                "supporting_quotes": ["q"],
            }
        )
    )
    assert CorpusViewImporter(tmp_path).import_instrument(instrument) == 1
    assert Evidence.objects.get().method == Evidence.Method.UNVERIFIED


def test_corpus_import_keeps_research_grounding_when_all_quotes_grounded(tmp_path):
    instrument = InstrumentFactory(ticker="ZZY")
    folder = tmp_path / "ZZY"
    folder.mkdir()
    (folder / "view_2010-01-01_FY_2009.json").write_text(
        json.dumps(
            {
                "ticker": "ZZY",
                "view_date": "2010-01-02",
                "filing_type": "10-K",
                "filing_date": "2010-01-01",
                "view_bps": 50,
                "confidence": "medium",
                "reasoning": "r",
                "supporting_quotes": ["q1", "q2"],
                "grounding": {"total_quotes": 3, "grounded": 2, "dropped": 1, "threshold": 90.0},
            }
        )
    )
    assert CorpusViewImporter(tmp_path).import_instrument(instrument) == 1
    rows = list(Evidence.objects.order_by("position"))
    assert [r.method for r in rows] == [Evidence.Method.CORPUS] * 2
    assert all(r.grounded and r.score == 90.0 for r in rows)
