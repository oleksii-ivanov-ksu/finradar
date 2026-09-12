"""Analysis endpoints: signals per instrument, view timelines, view detail with evidence,
and an on-demand generation trigger (asynchronous, idempotent)."""

from datetime import UTC, date, datetime

from django.shortcuts import get_object_or_404
from django.utils.translation import gettext as _
from rest_framework import generics, status
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.analysis.models import InvestmentView, MethodRun
from apps.analysis.serializers import MethodRunSerializer, ViewDetailSerializer, ViewListSerializer
from apps.analysis.services import ViewService
from apps.analysis.tasks import generate_view_for_filing
from apps.market.models import Filing, Instrument
from apps.market.services import InstrumentService
from core import idempotency
from core.cache import cached, versioned_key


def _as_of(request: Request) -> datetime | None:
    raw = request.query_params.get("as_of")
    if not raw:
        return None
    return datetime.combine(date.fromisoformat(raw), datetime.min.time(), tzinfo=UTC)


class SignalListView(APIView):
    """Latest view per tracked instrument, optionally as of a past date (point-in-time).

    Cached in Redis (5 min, invalidated when a new view is stored)."""

    def get(self, request: Request) -> Response:
        as_of = _as_of(request)
        key = versioned_key("signals", as_of.date().isoformat() if as_of else "latest")

        def produce():
            instruments = InstrumentService.list_with_latest("tracked")
            rows = ViewService.latest_per_instrument(instruments, as_of=as_of).order_by(
                "instrument__ticker"
            )
            return ViewListSerializer(rows, many=True).data

        return Response(cached(key, 300, produce))


class InstrumentViewsView(generics.ListAPIView):
    serializer_class = ViewListSerializer
    pagination_class = None

    def get_queryset(self):
        instrument = get_object_or_404(Instrument, ticker=self.kwargs["ticker"].upper())
        return ViewService.timeline(instrument, as_of=_as_of(self.request))


class ViewDetailView(generics.RetrieveAPIView):
    serializer_class = ViewDetailSerializer
    queryset = InvestmentView.objects.select_related("instrument", "filing").prefetch_related(
        "evidence"
    )


class GenerateViewView(APIView):
    """``POST /instruments/<ticker>/generate/`` — queue the pipeline for the latest parsed filing."""

    def post(self, request: Request, ticker: str) -> Response:
        instrument = get_object_or_404(Instrument, ticker=ticker.upper())
        key = request.headers.get("Idempotency-Key")
        cached = idempotency.get(request.user.id, key)
        if cached is not None:
            return Response(cached, status=status.HTTP_202_ACCEPTED)
        filing = (
            instrument.filings.filter(status=Filing.Status.PARSED).order_by("-filing_date").first()
        )
        if filing is None:
            return Response(
                {"error": _("This company has no parsed report yet.")},
                status=status.HTTP_409_CONFLICT,
            )
        existing = ViewService.existing_for(filing)
        if existing is not None and not request.data.get("force"):
            payload = {"status": "ready", "view_id": str(existing.id), "filing_id": str(filing.id)}
        else:
            task = generate_view_for_filing.delay(str(filing.id), bool(request.data.get("force")))
            payload = {"status": "queued", "task_id": task.id, "filing_id": str(filing.id)}
        idempotency.store(request.user.id, key, payload)
        return Response(payload, status=status.HTTP_202_ACCEPTED)


class FilingRunsView(generics.ListAPIView):
    serializer_class = MethodRunSerializer
    pagination_class = None

    def get_queryset(self):
        return MethodRun.objects.filter(filing_id=self.kwargs["filing_id"]).order_by("-created_at")
