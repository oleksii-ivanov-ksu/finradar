"""Read-only market endpoints. Views stay thin: querysets come from services."""

import json
from datetime import date, timedelta

from django.db.models import Q
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import generics
from rest_framework.permissions import AllowAny
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.market.models import (
    BenchmarkSectorWeight,
    EconomicIndicator,
    IndexMembershipChange,
    Instrument,
    InstrumentQuote,
    MarketRiskPremium,
    NewsItem,
    SectorSnapshot,
    TreasuryRate,
)
from apps.market.serializers import (
    AnalystConsensusSerializer,
    AnalystEstimateSerializer,
    CorporateEventSerializer,
    FilingSerializer,
    FinancialMetricRecordSerializer,
    FundamentalRecordSerializer,
    InsiderStatSerializer,
    InsiderTradeSerializer,
    InstrumentDetailSerializer,
    InstrumentListSerializer,
    InstrumentQuoteSerializer,
    MetricsSnapshotSerializer,
    NewsItemSerializer,
    PriceBarSerializer,
    RevenueSegmentSerializer,
    SectorSnapshotSerializer,
    TreasuryRateSerializer,
)
from apps.market.services import (
    AnalystConsensusService,
    CalendarService,
    FilingService,
    FilingTextService,
    FundamentalService,
    InstrumentService,
    MacroService,
    MarketHoursService,
    PriceService,
)
from core.cache import cached, versioned_key
from core.paging import slice_page


def _instrument_or_404(ticker: str) -> Instrument:
    return get_object_or_404(Instrument, ticker=ticker.upper())


class InstrumentListView(generics.ListAPIView):
    serializer_class = InstrumentListSerializer
    """``?scope=tracked`` (default) | ``all`` | ``universe``; search, sector/exchange filters."""

    search_fields = ["ticker", "name"]
    filterset_fields = ["sector", "exchange", "country", "fmp_coverage", "is_tracked"]
    ordering_fields = [
        "ticker",
        "name",
        "sector",
        "market_cap",
        "last_price_close",
        "last_filing_date",
    ]
    ordering = ["ticker"]

    def get_queryset(self):
        scope = self.request.query_params.get("scope", "tracked")
        return InstrumentService.list_with_latest(
            scope if scope in ("tracked", "all", "universe") else "tracked"
        )

    def list(self, request, *args, **kwargs):
        # The tracked screener list is requested on most pages: cache it for 5 minutes.
        if (
            request.query_params.get("scope", "tracked") == "tracked"
            and len(request.query_params) <= 2
        ):
            key = versioned_key("market", "tracked", request.query_params.get("page_size", ""))
            return Response(
                cached(
                    key,
                    300,
                    lambda: json.loads(
                        json.dumps(
                            super(InstrumentListView, self).list(request, *args, **kwargs).data
                        )
                    ),
                )
            )
        return super().list(request, *args, **kwargs)


class InstrumentDetailView(generics.RetrieveAPIView):
    serializer_class = InstrumentDetailSerializer
    lookup_field = "ticker"

    def get_object(self):
        return get_object_or_404(
            InstrumentService.list_with_latest("all"), ticker=self.kwargs["ticker"].upper()
        )


class SectorListView(APIView):
    def get(self, request: Request) -> Response:
        return Response(
            cached(
                versioned_key("market", "sectors"),
                3600,
                lambda: {"sectors": InstrumentService.sectors()},
            )
        )


class InstrumentPricesView(generics.ListAPIView):
    serializer_class = PriceBarSerializer
    pagination_class = None

    def get_queryset(self):
        params = self.request.query_params
        start = date.fromisoformat(params["from"]) if params.get("from") else None
        end = date.fromisoformat(params["to"]) if params.get("to") else None
        return PriceService.bars(_instrument_or_404(self.kwargs["ticker"]), start, end)


class InstrumentFilingsView(generics.ListAPIView):
    serializer_class = FilingSerializer

    def get_queryset(self):
        return FilingService.for_instrument(
            _instrument_or_404(self.kwargs["ticker"])
        ).select_related("instrument")


class FilingPassagesView(APIView):
    """``?from=52&to=62`` — a window of the report's text (at most 40 passages) for the reader."""

    MAX_WINDOW = 40

    def get(self, request: Request, filing_id) -> Response:
        filing = FilingService.get(filing_id)
        passages = FilingTextService.passages(filing) if filing else []
        if not passages:
            return Response({"error": "no stored text"}, status=404)
        try:
            start = max(0, int(request.query_params.get("from", 0)))
            stop = int(request.query_params.get("to", start + 9)) + 1
        except ValueError:
            return Response({"error": "from and to must be integers"}, status=400)
        window = passages[start : min(stop, start + self.MAX_WINDOW)]
        return Response(
            {
                "filing_id": str(filing.id),
                "ticker": filing.instrument.ticker,
                "form": filing.form,
                "filing_date": filing.filing_date.isoformat(),
                "edgar_url": filing.edgar_url,
                "version": FilingTextService.version(filing),
                "total": len(passages),
                "passages": [
                    {"index": p.index, "section": p.section, "text": p.text} for p in window
                ],
            }
        )


class InstrumentFundamentalsView(generics.ListAPIView):
    serializer_class = FundamentalRecordSerializer

    def get_queryset(self):
        params = self.request.query_params
        return FundamentalService.records(
            _instrument_or_404(self.kwargs["ticker"]),
            params.get("statement"),
            params.get("period_type"),
        )


class InstrumentEstimatesView(APIView):
    """``?period_type=quarter|annual`` — consensus estimates: the last reported period and
    the next eight, oldest first (provider data, context only)."""

    def get(self, request: Request, ticker: str) -> Response:
        instrument = _instrument_or_404(ticker)
        period_type = request.query_params.get("period_type", "quarter")
        today = date.today()
        past = instrument.estimates.filter(period_type=period_type, period_end__lt=today).order_by(
            "-period_end"
        )[:2]
        future = instrument.estimates.filter(
            period_type=period_type, period_end__gte=today
        ).order_by("period_end")[:8]
        rows = sorted([*past, *future], key=lambda e: e.period_end)
        return Response(AnalystEstimateSerializer(rows, many=True).data)


class InstrumentConsensusView(APIView):
    """Latest sell-side consensus snapshot (external data, comparison only); 404 when none."""

    def get(self, request: Request, ticker: str) -> Response:
        instrument = _instrument_or_404(ticker)
        row = AnalystConsensusService.get(instrument)
        if row is None:
            return Response({"error": "no consensus data"}, status=404)
        return Response(AnalystConsensusSerializer(row).data)


class EventListView(generics.ListAPIView):
    """``?from&to&tickers=A,B&macro=1`` — calendar rows for the given companies (and macro)."""

    serializer_class = CorporateEventSerializer
    pagination_class = None

    def list(self, request: Request, *args, **kwargs) -> Response:
        page = slice_page(request, self.get_queryset())
        return Response(self.get_serializer(page.rows, many=True).data, headers=page.headers)

    def get_queryset(self):
        params = self.request.query_params
        today = date.today()
        start = (
            date.fromisoformat(params["from"]) if params.get("from") else today - timedelta(days=30)
        )
        end = date.fromisoformat(params["to"]) if params.get("to") else today + timedelta(days=60)
        tickers = [t.strip().upper() for t in params.get("tickers", "").split(",") if t.strip()]
        instruments = list(Instrument.objects.filter(ticker__in=tickers)) if tickers else None
        return CalendarService.events(
            start, end, instruments, include_macro=params.get("macro", "1") != "0"
        )


class ExchangeStatusView(APIView):
    """Exchange sessions for the topbar chip: open/closed, next open/close (UTC), holidays."""

    def get(self, request: Request) -> Response:
        payload = cached(
            versioned_key("market", "exchanges"),
            60,
            lambda: [
                {
                    "exchange": st.exchange,
                    "name": st.name,
                    "timezone": st.timezone,
                    "is_open": st.is_open,
                    "opens_at": st.opens_at.isoformat() if st.opens_at else None,
                    "closes_at": st.closes_at.isoformat() if st.closes_at else None,
                    "early_close": st.early_close,
                    "holiday_name": st.holiday_name,
                    "fetched_at": st.fetched_at.isoformat() if st.fetched_at else None,
                    "next_holidays": st.next_holidays,
                    "session": {"open": "09:30", "close": "16:00", "days": "Mon–Fri"},
                }
                for st in MarketHoursService().states()
            ],
        )
        return Response(payload)


class TreasuryRatesView(APIView):
    """``?days=365`` — treasury curve history (latest first) plus the risk-free rate in use."""

    def get(self, request: Request) -> Response:
        days = min(int(request.query_params.get("days", 365)), 3660)
        since = date.today() - timedelta(days=days)
        rows = TreasuryRate.objects.filter(date__gte=since).order_by("-date")
        rf = MacroService.risk_free_rate()
        return Response(
            {
                "risk_free": {"tenor": "month3", "rate_pct": rf[0], "date": rf[1].isoformat()}
                if rf
                else None,
                "rows": TreasuryRateSerializer(rows, many=True).data,
            }
        )


class SectorSnapshotView(APIView):
    """``?level=sector|industry&days=1`` — latest snapshot (default) or a history window."""

    def get(self, request: Request) -> Response:
        level = request.query_params.get("level", "sector")
        days = int(request.query_params.get("days", 1))
        latest = SectorSnapshot.objects.filter(level=level).order_by("-date").first()
        if latest is None:
            return Response({"date": None, "rows": []})
        queryset = SectorSnapshot.objects.filter(level=level)
        if days <= 1:
            queryset = queryset.filter(date=latest.date)
        else:
            queryset = queryset.filter(date__gte=latest.date - timedelta(days=days))
        return Response(
            {
                "date": latest.date.isoformat(),
                "rows": SectorSnapshotSerializer(queryset.order_by("date", "name"), many=True).data,
            }
        )


class EconomicIndicatorView(APIView):
    """``?names=CPI,inflationRate&days=3650`` — macro series, oldest first."""

    def get(self, request: Request) -> Response:
        names = [n for n in request.query_params.get("names", "").split(",") if n]
        days = min(int(request.query_params.get("days", 3650)), 36500)
        since = date.today() - timedelta(days=days)
        queryset = EconomicIndicator.objects.filter(date__gte=since)
        if names:
            queryset = queryset.filter(name__in=names)
        series: dict[str, list] = {}
        for row in queryset.order_by("name", "date"):
            series.setdefault(row.name, []).append(
                {"date": row.date.isoformat(), "value": row.value}
            )
        premium = MarketRiskPremium.objects.filter(country__in=("United States", "US")).first()
        return Response(
            {
                "series": series,
                "risk_premium": {
                    "country": premium.country,
                    "country_risk_premium": premium.country_risk_premium,
                    "total_equity_risk_premium": premium.total_equity_risk_premium,
                    "retrieved_at": premium.retrieved_at.isoformat(),
                }
                if premium
                else None,
            }
        )


class InstrumentMetricsView(APIView):
    """TTM snapshot (key figures, scores, provider DCF/rating, facts, peers) and the
    point-in-time quarterly history of key metrics / ratios / growth."""

    def get(self, request: Request, ticker: str) -> Response:
        instrument = _instrument_or_404(ticker)
        snapshot = getattr(instrument, "metrics_snapshot", None)
        history = instrument.metric_records.filter(period_type="quarter").order_by(
            "kind", "period_end"
        )
        return Response(
            {
                "snapshot": MetricsSnapshotSerializer(snapshot).data if snapshot else None,
                "history": FinancialMetricRecordSerializer(history, many=True).data,
            }
        )


class InstrumentSegmentsView(APIView):
    def get(self, request: Request, ticker: str) -> Response:
        instrument = _instrument_or_404(ticker)
        rows = instrument.revenue_segments.order_by("kind", "period_end")
        return Response(RevenueSegmentSerializer(rows, many=True).data)


class InstrumentInsidersView(APIView):
    def get(self, request: Request, ticker: str) -> Response:
        instrument = _instrument_or_404(ticker)
        return Response(
            {
                "trades": InsiderTradeSerializer(
                    instrument.insider_trades.order_by("-filing_date")[:100], many=True
                ).data,
                "stats": InsiderStatSerializer(
                    instrument.insider_stats.order_by("-year", "-quarter")[:12], many=True
                ).data,
            }
        )


class InstrumentNewsView(APIView):
    """``?kind=press|news`` — headline-level items, newest first (title + link only)."""

    def get(self, request: Request, ticker: str) -> Response:
        instrument = _instrument_or_404(ticker)
        rows = instrument.news.order_by("-published_at")
        if request.query_params.get("kind") in ("press", "news"):
            rows = rows.filter(kind=request.query_params["kind"])
        return Response(NewsItemSerializer(rows[:60], many=True).data)


class NewsFeedView(APIView):
    """``?tickers=A,B&kind=press|news|general|company&q=text&days=7&page=0&limit=40``.

    ``kind=company`` = press + news for tracked companies. Returns ``{count, results,
    latest_at}`` — headline, publisher and link only (article bodies are never stored).
    """

    def get(self, request: Request) -> Response:
        params = request.query_params
        rows = NewsItem.objects.select_related("instrument").order_by("-published_at")
        tickers = [t for t in params.get("tickers", "").upper().split(",") if t]
        kind = params.get("kind", "")
        if tickers:
            rows = rows.filter(instrument__ticker__in=tickers)
        elif kind == "general":
            rows = rows.filter(kind="general")
        elif kind in ("press", "news"):
            rows = rows.filter(kind=kind, instrument__is_tracked=True)
        elif kind == "company":
            rows = rows.filter(kind__in=("press", "news"), instrument__is_tracked=True)
        else:
            rows = rows.filter(Q(instrument__is_tracked=True) | Q(kind="general"))
        if kind in ("press", "news") and tickers:
            rows = rows.filter(kind=kind)
        if params.get("q"):
            rows = rows.filter(title__icontains=params["q"][:80])
        days = int(params.get("days", 0) or 0)
        if days:
            rows = rows.filter(published_at__gte=timezone.now() - timedelta(days=days))
        limit = min(int(params.get("limit", 40)), 200)
        page = max(int(params.get("page", 0)), 0)
        count = rows.count()
        latest = rows.first()
        return Response(
            {
                "count": count,
                "latest_at": latest.published_at.isoformat() if latest else None,
                "results": NewsItemSerializer(
                    rows[page * limit : (page + 1) * limit], many=True
                ).data,
            }
        )


class TapeView(APIView):
    """Quotes of the benchmarks and the tracked universe for the ticker tape (delayed
    provider quotes with their own timestamp — the UI shows that time, never «live»).
    Public: the landing page shows the same tape and the data holds nothing personal."""

    permission_classes = [AllowAny]

    def get(self, request: Request) -> Response:
        def build():
            rows = (
                InstrumentQuote.objects.select_related("instrument")
                .filter(price__isnull=False)
                .filter(Q(instrument__is_tracked=True) | Q(instrument__ticker__in=("SPY", "QQQ")))
                .order_by("instrument__ticker")
            )
            items = [
                {
                    "ticker": q.instrument.ticker,
                    "name": q.instrument.name,
                    "price": str(q.price),
                    "change_pct": q.change_pct,
                    "is_etf": q.instrument.is_etf or q.instrument.ticker in ("SPY", "QQQ"),
                    "quote_at": q.quote_at.isoformat() if q.quote_at else None,
                }
                for q in rows
            ]
            items.sort(key=lambda x: (not x["is_etf"], x["ticker"]))
            latest = max((i["quote_at"] for i in items if i["quote_at"]), default=None)
            return {"items": items, "quote_at": latest}

        return Response(cached(versioned_key("market", "tape"), 60, build))


class MarketsOverviewView(APIView):
    """One payload for the Markets page: benchmark quotes, universe movers, latest 8-K,
    benchmark sector mixes and S&P 500 membership changes touching the universe."""

    def get(self, request: Request) -> Response:
        def build():
            benchmarks = []
            for ticker in ("SPY", "QQQ"):
                quote = (
                    InstrumentQuote.objects.select_related("instrument")
                    .filter(instrument__ticker=ticker)
                    .first()
                )
                if quote:
                    benchmarks.append(
                        {
                            "ticker": ticker,
                            "name": quote.instrument.name,
                            **InstrumentQuoteSerializer(quote).data,
                        }
                    )
            quotes = list(
                InstrumentQuote.objects.select_related("instrument")
                .filter(
                    instrument__is_tracked=True, instrument__is_etf=False, change_pct__isnull=False
                )
                .order_by("-change_pct")
            )

            def mover(q):
                return {
                    "ticker": q.instrument.ticker,
                    "name": q.instrument.name,
                    "sector": q.instrument.sector,
                    "price": str(q.price) if q.price is not None else None,
                    "change_pct": q.change_pct,
                    "quote_at": q.quote_at.isoformat() if q.quote_at else None,
                }

            gainers = [mover(q) for q in quotes[:8]]
            losers = [mover(q) for q in quotes[-8:][::-1]]
            weights = {}
            for row in BenchmarkSectorWeight.objects.select_related("instrument"):
                weights.setdefault(row.instrument.ticker, []).append(
                    {"sector": row.sector, "weight_pct": row.weight_pct}
                )
            universe = set(
                Instrument.objects.filter(is_tracked=True, is_etf=False).values_list(
                    "ticker", flat=True
                )
            )
            membership = [
                {
                    "date": r.date.isoformat(),
                    "symbol": r.symbol,
                    "added": r.added_security,
                    "removed_ticker": r.removed_ticker,
                    "removed": r.removed_security,
                    "reason": r.reason,
                }
                for r in IndexMembershipChange.objects.order_by("-date")[:2000]
                if r.symbol in universe or r.removed_ticker in universe
            ][:40]
            events = CorporateEventSerializer(
                CalendarService.events(
                    date.today() - timedelta(days=14), date.today() + timedelta(days=1)
                )
                .filter(kind="filing_8k")
                .order_by("-date")[:12],
                many=True,
            ).data
            quote_at = max((q.quote_at for q in quotes if q.quote_at), default=None)
            return {
                "quote_at": quote_at.isoformat() if quote_at else None,
                "benchmarks": benchmarks,
                "gainers": gainers,
                "losers": losers,
                "benchmark_weights": weights,
                "membership_changes": membership,
                "recent_8k": events,
            }

        return Response(cached(versioned_key("market", "markets-overview"), 300, build))
