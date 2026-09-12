"""Market data: instruments, universes, prices, fundamentals and SEC filings.

Every row that describes a moment in time carries the point-in-time fields of
``PointInTimeModel``; ``available_at`` is what as-of queries filter on. Provenance is
explicit (``source``) because the same instrument can be fed by FMP (live) and by the
research corpus (historical), and a ``quality_status`` distinguishes "value is zero"
from "value is missing".
"""

from django.db import models
from django.utils.translation import gettext_lazy as _

from core.models import BaseModel, PointInTimeModel


class DataSource(models.TextChoices):
    FMP = "fmp", "Financial Modeling Prep"
    RESEARCH_CORPUS = "research_corpus", "Research corpus 2006-2025"
    SEC_EDGAR = "sec_edgar", "SEC EDGAR"
    MANUAL = "manual", "Manual"


class QualityStatus(models.TextChoices):
    OK = "ok", "OK"
    MISSING = "missing", "Missing"
    NOT_COVERED = "not_covered", "Not covered by the data plan"
    STALE = "stale", "Stale"
    SUSPECT = "suspect", "Suspect"


class Instrument(BaseModel):
    ticker = models.CharField(max_length=12, unique=True)
    name = models.CharField(max_length=200)
    cik = models.CharField(max_length=10, blank=True, db_index=True)
    sector = models.CharField(max_length=64, blank=True, db_index=True)
    sub_industry = models.CharField(max_length=120, blank=True)
    industry = models.CharField(max_length=120, blank=True)
    exchange = models.CharField(max_length=32, blank=True, db_index=True)
    country = models.CharField(max_length=4, blank=True, db_index=True)
    currency = models.CharField(max_length=3, default="USD")
    market_cap = models.BigIntegerField(null=True, blank=True)
    is_etf = models.BooleanField(default=False)
    is_active = models.BooleanField(default=True)
    # Tracked instruments get the deep daily sync (prices, filings); the rest of the FMP
    # list is metadata only until someone uses the instrument.
    is_tracked = models.BooleanField(default=False, db_index=True)
    list_synced_at = models.DateTimeField(null=True, blank=True)
    tags = models.JSONField(default=list, blank=True)
    # Data-plan coverage discovered at sync time; the UI shows it, never hides it.
    fmp_coverage = models.CharField(
        max_length=16, choices=QualityStatus.choices, default=QualityStatus.MISSING
    )
    profile_synced_at = models.DateTimeField(null=True, blank=True)
    profile = models.JSONField(default=dict, blank=True)

    class Meta:
        ordering = ["ticker"]
        indexes = [models.Index(fields=["is_active", "is_tracked"])]

    def __str__(self) -> str:
        return self.ticker


class UniverseVersion(BaseModel):
    """A named, frozen set of instruments (e.g. ``default@2026-09-12``)."""

    name = models.CharField(max_length=64)
    version = models.CharField(max_length=32)
    description = models.TextField(blank=True)
    instruments = models.ManyToManyField(Instrument, related_name="universes", blank=True)
    is_default = models.BooleanField(default=False)

    class Meta:
        unique_together = [("name", "version")]
        ordering = ["name", "-version"]

    def __str__(self) -> str:
        return f"{self.name}@{self.version}"


class PriceBar(BaseModel):
    """Daily OHLCV close. ``available_at`` = end of the trading day (UTC)."""

    instrument = models.ForeignKey(Instrument, on_delete=models.CASCADE, related_name="prices")
    date = models.DateField()
    open = models.DecimalField(max_digits=14, decimal_places=4, null=True, blank=True)
    high = models.DecimalField(max_digits=14, decimal_places=4, null=True, blank=True)
    low = models.DecimalField(max_digits=14, decimal_places=4, null=True, blank=True)
    close = models.DecimalField(max_digits=14, decimal_places=4)
    volume = models.BigIntegerField(null=True, blank=True)
    source = models.CharField(max_length=16, choices=DataSource.choices)
    retrieved_at = models.DateTimeField()

    class Meta:
        unique_together = [("instrument", "date")]
        ordering = ["instrument", "date"]
        indexes = [models.Index(fields=["instrument", "-date"])]


class FundamentalRecord(PointInTimeModel, BaseModel):
    """One reported statement (income / balance / cash flow) for one fiscal period.

    ``values`` keeps the provider's fields verbatim; ``currency`` and ``unit`` are stored
    alongside so numbers are never shown without them. ``published_at`` is the filing
    accepted date; ``available_at`` defaults to it.
    """

    class Statement(models.TextChoices):
        INCOME = "income", "Income statement"
        BALANCE = "balance", "Balance sheet"
        CASH_FLOW = "cash_flow", "Cash flow"

    instrument = models.ForeignKey(
        Instrument, on_delete=models.CASCADE, related_name="fundamentals"
    )
    statement = models.CharField(max_length=16, choices=Statement.choices)
    period_type = models.CharField(max_length=8)  # quarter | annual
    fiscal_year = models.PositiveSmallIntegerField()
    fiscal_period = models.CharField(max_length=4)  # Q1..Q4 | FY
    currency = models.CharField(max_length=3, default="USD")
    unit = models.CharField(max_length=8, default="USD")
    values = models.JSONField(default=dict)
    source = models.CharField(max_length=16, choices=DataSource.choices)
    quality_status = models.CharField(
        max_length=16, choices=QualityStatus.choices, default=QualityStatus.OK
    )

    class Meta:
        unique_together = [
            ("instrument", "statement", "period_type", "fiscal_year", "fiscal_period")
        ]
        ordering = ["instrument", "-period_end"]


class Filing(PointInTimeModel, BaseModel):
    """A 10-K / 10-Q filing. The HTML lives in object storage under ``storage_key``."""

    class Status(models.TextChoices):
        DISCOVERED = "discovered", "Discovered"
        DOWNLOADED = "downloaded", "Downloaded"
        PARSED = "parsed", "Parsed"
        FAILED = "failed", "Failed"

    instrument = models.ForeignKey(Instrument, on_delete=models.CASCADE, related_name="filings")
    form = models.CharField(max_length=8, db_index=True)  # 10-K | 10-Q
    accession = models.CharField(max_length=32, blank=True)
    cik = models.CharField(max_length=10, blank=True)
    filing_date = models.DateField(db_index=True)
    index_url = models.URLField(max_length=400, blank=True)
    document_url = models.URLField(max_length=400)
    storage_key = models.CharField(max_length=200, blank=True)
    content_hash = models.CharField(max_length=64, blank=True)
    content_length = models.PositiveIntegerField(null=True, blank=True)
    parser_version = models.CharField(max_length=16, blank=True)
    sections_found = models.JSONField(default=list, blank=True)
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.DISCOVERED)
    error = models.TextField(blank=True)
    source = models.CharField(max_length=16, choices=DataSource.choices)

    class Meta:
        unique_together = [("instrument", "form", "filing_date")]
        ordering = ["instrument", "-filing_date"]
        indexes = [models.Index(fields=["status"]), models.Index(fields=["available_at"])]

    def __str__(self) -> str:
        return f"{self.instrument.ticker} {self.form} {self.filing_date}"

    @property
    def edgar_url(self) -> str:
        return self.index_url or self.document_url


class AnalystEstimate(BaseModel):
    """Consensus estimate for a fiscal period (FMP ``/analyst-estimates``).

    FMP does not expose when a consensus was published, so ``retrieved_at`` is the only
    honest availability stamp; historical runs treat these as context, not as
    point-in-time facts (see DATA_MODEL.md).
    """

    instrument = models.ForeignKey(Instrument, on_delete=models.CASCADE, related_name="estimates")
    period_end = models.DateField()
    period_type = models.CharField(max_length=8, default="quarter")
    eps_avg = models.FloatField(null=True, blank=True)
    eps_high = models.FloatField(null=True, blank=True)
    eps_low = models.FloatField(null=True, blank=True)
    revenue_avg = models.FloatField(null=True, blank=True)
    revenue_high = models.FloatField(null=True, blank=True)
    revenue_low = models.FloatField(null=True, blank=True)
    num_analysts_eps = models.PositiveSmallIntegerField(null=True, blank=True)
    num_analysts_revenue = models.PositiveSmallIntegerField(null=True, blank=True)
    source = models.CharField(max_length=16, choices=DataSource.choices)
    retrieved_at = models.DateTimeField()

    class Meta:
        unique_together = [("instrument", "period_end", "period_type")]
        ordering = ["instrument", "-period_end"]


class AnalystConsensus(BaseModel):
    """Latest snapshot of sell-side consensus for a company (FMP grades / price targets).

    External data shown for comparison only: it never enters the filing signal or the
    optimiser. One row per instrument, refreshed by the fundamentals sync.
    """

    instrument = models.OneToOneField(
        Instrument, on_delete=models.CASCADE, related_name="analyst_consensus"
    )
    strong_buy = models.PositiveSmallIntegerField(default=0)
    buy = models.PositiveSmallIntegerField(default=0)
    hold = models.PositiveSmallIntegerField(default=0)
    sell = models.PositiveSmallIntegerField(default=0)
    strong_sell = models.PositiveSmallIntegerField(default=0)
    consensus = models.CharField(max_length=24, blank=True)
    target_high = models.FloatField(null=True, blank=True)
    target_low = models.FloatField(null=True, blank=True)
    target_consensus = models.FloatField(null=True, blank=True)
    target_median = models.FloatField(null=True, blank=True)
    target_last_quarter_avg = models.FloatField(null=True, blank=True)
    target_last_quarter_count = models.PositiveSmallIntegerField(null=True, blank=True)
    target_last_year_avg = models.FloatField(null=True, blank=True)
    target_last_year_count = models.PositiveSmallIntegerField(null=True, blank=True)
    recent_grades = models.JSONField(default=list, blank=True)
    # [{date, firm, previous, new, action}]
    rating_history = models.JSONField(default=list, blank=True)
    # [{date, strong_buy, buy, hold, sell, strong_sell}] oldest first
    source = models.CharField(max_length=16, choices=DataSource.choices, default=DataSource.FMP)
    retrieved_at = models.DateTimeField()

    @property
    def total(self) -> int:
        return self.strong_buy + self.buy + self.hold + self.sell + self.strong_sell


class CorporateEvent(BaseModel):
    """Calendar rows: earnings dates, ex-dividend dates, macro releases."""

    class Kind(models.TextChoices):
        EARNINGS = "earnings", _("Earnings report")
        DIVIDEND = "dividend", _("Dividend")
        SPLIT = "split", _("Stock split")
        FILING_8K = "filing_8k", _("Material event (8-K)")
        MACRO = "macro", _("Macro event")

    instrument = models.ForeignKey(
        Instrument, on_delete=models.CASCADE, related_name="events", null=True, blank=True
    )
    kind = models.CharField(max_length=12, choices=Kind.choices, db_index=True)
    date = models.DateField(db_index=True)
    title = models.CharField(max_length=200)
    country = models.CharField(max_length=4, blank=True)
    impact = models.CharField(max_length=8, blank=True)  # macro: Low / Medium / High
    payload = models.JSONField(default=dict, blank=True)
    source = models.CharField(max_length=16, choices=DataSource.choices, default=DataSource.FMP)
    retrieved_at = models.DateTimeField()

    class Meta:
        unique_together = [("instrument", "kind", "date", "title")]
        ordering = ["date"]


# --- market context (phase A): exchanges, quotes, rates, sectors -------------------------


class ExchangeStatus(BaseModel):
    """Latest state of an exchange from FMP ``/all-exchange-market-hours``.

    ``opening_hour``/``closing_hour`` keep the provider strings (``"09:30 AM -04:00"`` or the
    literal ``"CLOSED"``); the schedule itself comes from ``MarketHoursService`` which knows the
    regular session and uses ``ExchangeHoliday`` for closures and half days.
    """

    exchange = models.CharField(max_length=16, unique=True)
    name = models.CharField(max_length=120, blank=True)
    timezone = models.CharField(max_length=48, default="America/New_York")
    is_open = models.BooleanField(default=False)
    opening_hour = models.CharField(max_length=32, blank=True)
    closing_hour = models.CharField(max_length=32, blank=True)
    fetched_at = models.DateTimeField()

    class Meta:
        ordering = ["exchange"]


class ExchangeHoliday(BaseModel):
    exchange = models.CharField(max_length=16, db_index=True)
    date = models.DateField(db_index=True)
    name = models.CharField(max_length=120, blank=True)
    is_closed = models.BooleanField(default=True)  # False = half day
    adj_open_time = models.CharField(max_length=8, blank=True)
    adj_close_time = models.CharField(max_length=8, blank=True)
    retrieved_at = models.DateTimeField()

    class Meta:
        unique_together = [("exchange", "date")]
        ordering = ["exchange", "date"]


class InstrumentQuote(BaseModel):
    """Delayed provider quote (``/batch-quote``); ``quote_at`` is the provider timestamp and is
    the only time the UI may show next to the price — never "real-time"."""

    instrument = models.OneToOneField(Instrument, on_delete=models.CASCADE, related_name="quote")
    price = models.DecimalField(max_digits=16, decimal_places=4, null=True, blank=True)
    change = models.DecimalField(max_digits=16, decimal_places=4, null=True, blank=True)
    change_pct = models.FloatField(null=True, blank=True)
    volume = models.BigIntegerField(null=True, blank=True)
    day_low = models.DecimalField(max_digits=16, decimal_places=4, null=True, blank=True)
    day_high = models.DecimalField(max_digits=16, decimal_places=4, null=True, blank=True)
    year_low = models.DecimalField(max_digits=16, decimal_places=4, null=True, blank=True)
    year_high = models.DecimalField(max_digits=16, decimal_places=4, null=True, blank=True)
    price_avg_50 = models.DecimalField(max_digits=16, decimal_places=4, null=True, blank=True)
    price_avg_200 = models.DecimalField(max_digits=16, decimal_places=4, null=True, blank=True)
    open = models.DecimalField(max_digits=16, decimal_places=4, null=True, blank=True)
    previous_close = models.DecimalField(max_digits=16, decimal_places=4, null=True, blank=True)
    market_cap = models.BigIntegerField(null=True, blank=True)
    quote_at = models.DateTimeField(null=True, blank=True)
    retrieved_at = models.DateTimeField()


class TreasuryRate(BaseModel):
    """US treasury curve for a day (percent). ``month3`` is the risk-free rate used by the
    return-per-risk metric; a proposal stores the rate it used (point-in-time)."""

    date = models.DateField(unique=True)
    month1 = models.FloatField(null=True, blank=True)
    month2 = models.FloatField(null=True, blank=True)
    month3 = models.FloatField(null=True, blank=True)
    month6 = models.FloatField(null=True, blank=True)
    year1 = models.FloatField(null=True, blank=True)
    year2 = models.FloatField(null=True, blank=True)
    year3 = models.FloatField(null=True, blank=True)
    year5 = models.FloatField(null=True, blank=True)
    year7 = models.FloatField(null=True, blank=True)
    year10 = models.FloatField(null=True, blank=True)
    year20 = models.FloatField(null=True, blank=True)
    year30 = models.FloatField(null=True, blank=True)
    retrieved_at = models.DateTimeField()

    class Meta:
        ordering = ["-date"]


class EconomicIndicator(BaseModel):
    """Macro series from ``/economic-indicators`` (CPI, inflationRate, unemploymentRate,
    federalFunds, …): one row per (name, date)."""

    name = models.CharField(max_length=48, db_index=True)
    date = models.DateField()
    value = models.FloatField()
    retrieved_at = models.DateTimeField()

    class Meta:
        unique_together = [("name", "date")]
        ordering = ["name", "-date"]


class SectorSnapshot(BaseModel):
    """Daily sector/industry averages from FMP (``exchange`` scoped): price change of the day
    and aggregate P/E. ``level`` tells whether ``name`` is a sector or an industry."""

    class Level(models.TextChoices):
        SECTOR = "sector", "Sector"
        INDUSTRY = "industry", "Industry"

    date = models.DateField(db_index=True)
    exchange = models.CharField(max_length=16, default="NASDAQ")
    level = models.CharField(max_length=8, choices=Level.choices, default=Level.SECTOR)
    name = models.CharField(max_length=120)
    average_change = models.FloatField(null=True, blank=True)
    pe = models.FloatField(null=True, blank=True)
    retrieved_at = models.DateTimeField()

    class Meta:
        unique_together = [("date", "exchange", "level", "name")]
        ordering = ["-date", "name"]


class MarketRiskPremium(BaseModel):
    country = models.CharField(max_length=64, unique=True)
    continent = models.CharField(max_length=32, blank=True)
    country_risk_premium = models.FloatField(null=True, blank=True)
    total_equity_risk_premium = models.FloatField(null=True, blank=True)
    retrieved_at = models.DateTimeField()


class IndexMembershipChange(BaseModel):
    """S&P 500 constituent changes (``/historical-sp500-constituent``) — the survivorship
    control for the 2006–2025 corpus: which of our 100 were added/removed and when."""

    index = models.CharField(max_length=16, default="SP500", db_index=True)
    date = models.DateField(db_index=True)
    symbol = models.CharField(max_length=12, blank=True)
    added_security = models.CharField(max_length=200, blank=True)
    removed_ticker = models.CharField(max_length=12, blank=True)
    removed_security = models.CharField(max_length=200, blank=True)
    reason = models.TextField(blank=True)
    retrieved_at = models.DateTimeField()

    class Meta:
        unique_together = [("index", "date", "symbol", "removed_ticker")]
        ordering = ["-date"]


class BenchmarkSectorWeight(BaseModel):
    """Sector mix of a benchmark ETF (``/etf/sector-weightings``) for the 'active sector
    bets' comparison."""

    instrument = models.ForeignKey(
        Instrument, on_delete=models.CASCADE, related_name="benchmark_sector_weights"
    )
    sector = models.CharField(max_length=64)
    weight_pct = models.FloatField()
    retrieved_at = models.DateTimeField()

    class Meta:
        unique_together = [("instrument", "sector")]
        ordering = ["instrument", "-weight_pct"]
