from datetime import date

import factory
from django.utils import timezone

from apps.analysis.models import Evidence, InvestmentView
from apps.market.models import DataSource
from apps.market.tests.factories import FilingFactory, InstrumentFactory


class InvestmentViewFactory(factory.django.DjangoModelFactory):
    class Meta:
        model = InvestmentView

    instrument = factory.SubFactory(InstrumentFactory)
    filing = factory.SubFactory(
        FilingFactory,
        instrument=factory.SelfAttribute("..instrument"),
        filing_date=factory.SelfAttribute("..filing_date"),
    )
    architecture_id = "one_stage"
    source = DataSource.FMP
    filing_type = "10-Q"
    filing_date = date(2026, 8, 7)
    view_date = date(2026, 8, 8)
    view_bps = 85
    confidence = "medium"
    reasoning = "Guidance raised on strong demand."
    published_at = factory.LazyFunction(timezone.now)
    available_at = factory.LazyFunction(timezone.now)


class EvidenceFactory(factory.django.DjangoModelFactory):
    class Meta:
        model = Evidence

    view = factory.SubFactory(InvestmentViewFactory)
    position = factory.Sequence(lambda n: n)
    quote = "we are raising our earnings guidance"
    grounded = True
    score = 100.0
    method = "exact"
