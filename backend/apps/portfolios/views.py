from datetime import date, timedelta
from decimal import Decimal

from django.db import transaction
from django.db.models import Sum
from django.shortcuts import get_object_or_404
from django.utils import timezone
from django.utils.translation import gettext as _
from rest_framework import generics, status
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.market.models import Instrument
from apps.market.services import PriceService
from apps.market.tasks import activate_instrument
from apps.portfolios.models import Portfolio
from apps.portfolios.serializers import (
    ApplySerializer,
    DecisionSerializer,
    NotificationSerializer,
    PortfolioSerializer,
    ProposalCreateSerializer,
    ProposalSerializer,
    TransactionCreateSerializer,
    TransactionSerializer,
    ValuationSerializer,
    proposal_payload,
)
from apps.portfolios.services import (
    NotificationService,
    PortfolioService,
    ProposalApplyService,
    ProposalService,
    ReportService,
    TransactionService,
    ValuationService,
)
from apps.portfolios.tasks import compute_proposal
from apps.users.services import ProfileService
from core import idempotency
from core.cache import bump, cached, versioned_key
from core.paging import slice_page


def _portfolio(request: Request, pk) -> Portfolio:
    return get_object_or_404(PortfolioService.for_user(request.user), pk=pk)


class PortfolioListCreateView(generics.ListCreateAPIView):
    serializer_class = PortfolioSerializer
    pagination_class = None

    def get_queryset(self):
        return PortfolioService.for_user(self.request.user)

    def perform_create(self, serializer):
        serializer.save(
            owner=self.request.user, profile_version=ProfileService.current(self.request.user)
        )


class PortfolioDetailView(generics.RetrieveUpdateDestroyAPIView):
    serializer_class = PortfolioSerializer

    def get_queryset(self):
        return PortfolioService.for_user(self.request.user)


class PortfolioValuationView(APIView):
    """``GET /portfolios/<id>/valuation/?as_of=YYYY-MM-DD`` — positions marked to market."""

    def get(self, request: Request, pk) -> Response:
        portfolio = _portfolio(request, pk)
        as_of = (
            date.fromisoformat(request.query_params["as_of"])
            if request.query_params.get("as_of")
            else None
        )
        key = versioned_key(
            f"portfolio:{pk}", "valuation", as_of or "today", portfolio.updated_at.timestamp()
        )
        return Response(
            cached(
                key,
                120,
                lambda: ValuationSerializer(ValuationService().valuate(portfolio, as_of)).data,
            )
        )


class PortfolioHistoryView(APIView):
    """Daily total value vs the benchmark, both normalised to 0 % at the start of the period."""

    PERIODS = {"1m": 31, "3m": 92, "6m": 183, "1y": 366, "3y": 1096, "all": 3650}

    def get(self, request: Request, pk) -> Response:
        portfolio = _portfolio(request, pk)
        period = request.query_params.get("period", "1y")
        benchmark_ticker = request.query_params.get("benchmark", portfolio.benchmark).upper()
        key = versioned_key(
            f"portfolio:{pk}", "history", period, benchmark_ticker, portfolio.updated_at.timestamp()
        )

        def produce():
            end = date.today()
            if period == "ytd":
                start = date(end.year, 1, 1) - timedelta(days=1)
            else:
                start = end - timedelta(days=self.PERIODS.get(period, 366))
            series = ValuationService.value_series(portfolio, start, end)
            benchmark = Instrument.objects.filter(ticker=benchmark_ticker).first()
            bench = (
                list(PriceService.bars(benchmark, start, end).values("date", "close"))
                if benchmark
                else []
            )
            return {
                "period": request.query_params.get("period", "1y"),
                "portfolio": _normalise(series, "value"),
                "benchmark": {
                    "ticker": benchmark_ticker,
                    "series": _normalise(
                        [
                            {"date": b["date"].isoformat(), "value": float(b["close"])}
                            for b in bench
                        ],
                        "value",
                    ),
                },
            }

        return Response(cached(key, 600, produce))


class TransactionSummaryView(APIView):
    """Ledger aggregates for the Operations screen (the table itself is paged)."""

    def get(self, request: Request, pk) -> Response:
        portfolio = _portfolio(request, pk)
        rows = portfolio.transactions
        year = timezone.now().year
        deposited = rows.filter(kind="deposit").aggregate(s=Sum("amount"))["s"] or Decimal("0")
        dividends = rows.filter(kind="dividend").aggregate(s=Sum("amount"))["s"] or Decimal("0")
        withdrawn = rows.filter(kind="withdrawal").aggregate(s=Sum("amount"))["s"] or Decimal("0")
        fees = rows.aggregate(s=Sum("fee"))["s"] or Decimal("0")
        fee_rows = rows.filter(kind="fee").aggregate(s=Sum("amount"))["s"] or Decimal("0")
        return Response(
            {
                "deposited": str(deposited),
                "withdrawn": str(-withdrawn),
                "dividends": str(dividends),
                "fees": str(fees - fee_rows),
                "count_this_year": rows.filter(executed_at__year=year).count(),
                "total": rows.count(),
            }
        )


class TransactionListCreateView(APIView):
    def get(self, request: Request, pk) -> Response:
        """``?limit=&offset=`` page of the ledger (newest first); ``X-Total-Count`` = size.
        ``?ticker=`` narrows it to one company (the position modal)."""
        portfolio = _portfolio(request, pk)
        rows = portfolio.transactions.select_related("instrument")
        ticker = (request.query_params.get("ticker") or "").upper()
        if ticker:
            rows = rows.filter(instrument__ticker=ticker)
        page = slice_page(request, rows)
        return Response(TransactionSerializer(page.rows, many=True).data, headers=page.headers)

    def post(self, request: Request, pk) -> Response:
        portfolio = _portfolio(request, pk)
        serializer = TransactionCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        row, error = TransactionService().record(portfolio, **serializer.validated_data)
        if row is None:
            return Response({"error": error}, status=status.HTTP_400_BAD_REQUEST)
        bump(f"portfolio:{pk}")
        if row.instrument_id and not row.instrument.is_tracked:
            activate_instrument.delay(str(row.instrument_id))
        return Response(TransactionSerializer(row).data, status=status.HTTP_201_CREATED)


def _normalise(series: list[dict], key: str) -> list[dict]:
    if not series:
        return []
    base = series[0][key]
    if not base:
        return series
    return [
        {"date": row["date"], "value": row[key], "pct": round((row[key] / base - 1) * 100, 2)}
        for row in series
    ]


class ProposalListCreateView(APIView):
    """``POST`` queues a computation (Idempotency-Key honoured); ``GET`` lists proposals."""

    def get(self, request: Request, pk) -> Response:
        portfolio = _portfolio(request, pk)
        rows = ProposalService.for_portfolio(portfolio).prefetch_related("decisions")
        return Response([ProposalSerializer(proposal_payload(p)).data for p in rows])

    def post(self, request: Request, pk) -> Response:
        portfolio = _portfolio(request, pk)
        key = request.headers.get("Idempotency-Key")
        cached = idempotency.get(request.user.id, key)
        if cached is not None:
            return Response(cached, status=status.HTTP_202_ACCEPTED)
        serializer = ProposalCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        proposal, error = ProposalService().create(
            portfolio, request.user, **serializer.validated_data
        )
        if proposal is None:
            return Response({"error": error}, status=status.HTTP_400_BAD_REQUEST)
        transaction.on_commit(lambda: compute_proposal.delay(str(proposal.id)))
        payload = {"id": str(proposal.id), "status": proposal.status}
        idempotency.store(request.user.id, key, payload)
        return Response(payload, status=status.HTTP_202_ACCEPTED)


class ProposalDetailView(APIView):
    def get(self, request: Request, pk, proposal_id) -> Response:
        proposal = ProposalService.get(_portfolio(request, pk), proposal_id)
        if proposal is None:
            return Response({"error": _("Proposal not found.")}, status=status.HTTP_404_NOT_FOUND)
        return Response(ProposalSerializer(proposal_payload(proposal)).data)


class ProposalDecisionView(APIView):
    def post(self, request: Request, pk, proposal_id) -> Response:
        proposal = ProposalService.get(_portfolio(request, pk), proposal_id)
        if proposal is None:
            return Response({"error": _("Proposal not found.")}, status=status.HTTP_404_NOT_FOUND)
        serializer = DecisionSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        key = request.headers.get("Idempotency-Key")
        cached = idempotency.get(request.user.id, key)
        if cached is not None:
            return Response(cached)
        decision, error = ProposalService().decide(
            proposal, request.user, **serializer.validated_data
        )
        if decision is None:
            return Response({"error": error}, status=status.HTTP_409_CONFLICT)
        proposal.refresh_from_db()
        payload = ProposalSerializer(proposal_payload(proposal)).data
        idempotency.store(request.user.id, key, payload)
        return Response(payload, status=status.HTTP_201_CREATED)


class ProposalApplyView(APIView):
    """``GET`` previews the batch of ledger operations; ``POST {plan_hash}`` executes it.

    The hash binds the confirmation to the exact rows the person saw (double confirm in the
    UI); a changed price or holding makes the POST fail with ``plan_changed``.
    """

    def get(self, request: Request, pk, proposal_id) -> Response:
        proposal = ProposalService.get(_portfolio(request, pk), proposal_id)
        if proposal is None:
            return Response({"error": _("Proposal not found.")}, status=status.HTTP_404_NOT_FOUND)
        return Response(ProposalApplyService().plan(proposal).as_dict())

    def post(self, request: Request, pk, proposal_id) -> Response:
        proposal = ProposalService.get(_portfolio(request, pk), proposal_id)
        if proposal is None:
            return Response({"error": _("Proposal not found.")}, status=status.HTTP_404_NOT_FOUND)
        serializer = ApplySerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        key = request.headers.get("Idempotency-Key")
        cached = idempotency.get(request.user.id, key)
        if cached is not None:
            return Response(cached)
        plan, error, code = ProposalApplyService().apply(
            proposal, request.user, serializer.validated_data["plan_hash"]
        )
        if error:
            return Response(
                {"error": error, "code": code, "plan": plan.as_dict() if plan else None},
                status=status.HTTP_409_CONFLICT,
            )
        bump(f"portfolio:{pk}")
        proposal.refresh_from_db()
        payload = {
            "proposal": ProposalSerializer(proposal_payload(proposal)).data,
            "plan": plan.as_dict(),
        }
        idempotency.store(request.user.id, key, payload)
        return Response(payload, status=status.HTTP_201_CREATED)


class NotificationListView(APIView):
    """``GET`` latest notifications (+ unread count); ``POST {ids?}`` marks read."""

    def get(self, request: Request) -> Response:
        rows = NotificationService.for_user(request.user)[:30]
        unread = NotificationService.for_user(request.user, unread_only=True).count()
        return Response({"unread": unread, "results": NotificationSerializer(rows, many=True).data})

    def post(self, request: Request) -> Response:
        marked = NotificationService.mark_read(request.user, request.data.get("ids"))
        return Response({"marked": marked})


class PortfolioReportView(APIView):
    """Structured report (positions → views → grounded quotes) for the printable page."""

    def get(self, request: Request, pk) -> Response:
        portfolio = _portfolio(request, pk)
        as_of = (
            date.fromisoformat(request.query_params["as_of"])
            if request.query_params.get("as_of")
            else None
        )
        return Response(ReportService().build(portfolio, as_of))
