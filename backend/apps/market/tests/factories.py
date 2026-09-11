from datetime import date
from decimal import Decimal

import factory
from django.utils import timezone

from apps.market.models import DataSource, Filing, Instrument, PriceBar, UniverseVersion


class InstrumentFactory(factory.django.DjangoModelFactory):
    class Meta:
        model = Instrument
        django_get_or_create = ["ticker"]

    ticker = factory.Sequence(lambda n: f"T{n:03d}")
    name = factory.LazyAttribute(lambda o: f"{o.ticker} Corp")
    sector = "Industrials"
    exchange = "NYSE"
    country = "US"
    is_tracked = True


class UniverseVersionFactory(factory.django.DjangoModelFactory):
    class Meta:
        model = UniverseVersion

    name = "default"
    version = factory.Sequence(lambda n: f"v{n}")
    is_default = True


class PriceBarFactory(factory.django.DjangoModelFactory):
    class Meta:
        model = PriceBar

    instrument = factory.SubFactory(InstrumentFactory)
    date = factory.Sequence(lambda n: date(2026, 1, 1).replace(day=1 + n % 28))
    close = Decimal("100.0")
    source = DataSource.FMP
    retrieved_at = factory.LazyFunction(timezone.now)


class FilingFactory(factory.django.DjangoModelFactory):
    class Meta:
        model = Filing

    instrument = factory.SubFactory(InstrumentFactory)
    form = "10-Q"
    filing_date = date(2026, 8, 7)
    document_url = "https://www.sec.gov/Archives/edgar/data/1/0001-26-000001/doc.htm"
    index_url = (
        "https://www.sec.gov/Archives/edgar/data/1/0001-26-000001/0000000001-26-000001-index.htm"
    )
    published_at = factory.LazyFunction(timezone.now)
    available_at = factory.LazyFunction(timezone.now)
    source = DataSource.FMP
