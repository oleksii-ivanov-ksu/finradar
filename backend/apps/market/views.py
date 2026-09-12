"""Read-only market endpoints. Views stay thin: querysets come from services."""

import json
from datetime import date, timedelta

from django.shortcuts import get_object_or_404
from rest_framework import generics
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.market.models import Instrument
from apps.market.serializers import (
    AnalystConsensusSerializer,
    AnalystEstimateSerializer,
    CorporateEventSerializer,
    FilingSerializer,
    FundamentalRecordSerializer,
    InstrumentDetailSerializer,
    InstrumentListSerializer,
    PriceBarSerializer,
)
from apps.market.services import (
    AnalystConsensusService,
    CalendarService,
    FilingService,
    FundamentalService,
    InstrumentService,
    PriceService,
)
from core.cache import cached, versioned_key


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
