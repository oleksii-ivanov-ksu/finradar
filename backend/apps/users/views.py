from dataclasses import asdict

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db.models import Count
from django.utils.translation import get_language
from django.utils.translation import gettext as _
from rest_framework import status
from rest_framework.permissions import AllowAny
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.market.models import Instrument
from apps.portfolios.models import Portfolio, ProposalVersion
from apps.users.serializers import (
    ProfileDraftSerializer,
    ProfileSubmitSerializer,
    ProfileVersionSerializer,
    RegisterSerializer,
    UserSerializer,
)
from apps.users.services import (
    BLOCKS,
    INDUSTRY_SCREENS,
    QUESTIONNAIRE_VERSION,
    ProfileBlockedError,
    ProfileDraftService,
    ProfileMapper,
    ProfileService,
)
from apps.users.services.compliance_service import ComplianceService
from apps.users.services.outcomes_service import OutcomesService
from apps.users.use_cases import CreateDemoUserUseCase, RegisterUserInput, RegisterUserUseCase


def _auth_payload(output) -> dict:
    return {
        "access": output.access,
        "refresh": output.refresh,
        "user": UserSerializer(output.user).data,
    }


class RegisterView(APIView):
    permission_classes = [AllowAny]
    authentication_classes: list = []

    def post(self, request: Request) -> Response:
        if not settings.USERS_SELF_REGISTRATION:
            return Response(
                {"detail": _("Self-registration is disabled. Accounts are issued on request.")},
                status=status.HTTP_403_FORBIDDEN,
            )
        serializer = RegisterSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        output = RegisterUserUseCase().execute(RegisterUserInput(**serializer.validated_data))
        if not output.success:
            return Response({"error": output.error}, status=status.HTTP_400_BAD_REQUEST)
        return Response(_auth_payload(output), status=status.HTTP_201_CREATED)


class DemoLoginView(APIView):
    """Creates a fresh demo user with a seeded portfolio and returns tokens."""

    permission_classes = [AllowAny]
    authentication_classes: list = []

    def post(self, request: Request) -> Response:
        return Response(
            _auth_payload(CreateDemoUserUseCase().execute(get_language() or "en")),
            status=status.HTTP_201_CREATED,
        )


class MeView(APIView):
    def get(self, request: Request) -> Response:
        return Response(UserSerializer(request.user).data)

    def patch(self, request: Request) -> Response:
        serializer = UserSerializer(request.user, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(serializer.data)


def _dynamic_options() -> dict[str, list[dict]]:
    """Sector and industry-screen options from the tracked universe, with company counts."""
    tracked = Instrument.objects.filter(is_tracked=True, is_active=True)
    sectors = [
        {"value": row["sector"], "label": row["sector"], "count": row["n"]}
        for row in tracked.exclude(sector="")
        .values("sector")
        .annotate(n=Count("id"))
        .order_by("sector")
    ]
    by_industry = {
        row["industry"]: row["n"]
        for row in tracked.exclude(industry="").values("industry").annotate(n=Count("id"))
    }
    industries = []
    for key, names in INDUSTRY_SCREENS.items():
        count = sum(by_industry.get(name, 0) for name in names)
        if count:
            industries.append({"value": key, "label": key, "count": count, "industries": names})
    return {"sectors": sectors, "industries": industries}


def _questionnaire_payload() -> dict:
    dynamic = _dynamic_options()
    blocks = []
    for block in BLOCKS:
        items = []
        for item in block["items"]:
            data = {k: v for k, v in item.items() if k not in ("options",)}
            data["options"] = dynamic.get(item.get("dynamic", ""), item["options"])
            items.append(data)
        blocks.append({"key": block["key"], "title": block["title"], "items": items})
    return {"version": QUESTIONNAIRE_VERSION, "blocks": blocks}


def _reference(params) -> tuple[float, float] | None:
    try:
        return OutcomesService.reference(params.max_position_weight, params.max_sector_weight)
    except Exception:  # noqa: BLE001 - the illustration is optional
        return None


def _derive(answers: dict) -> dict:
    """Preview payload: partial answers allowed (the wizard asks after every block)."""
    params = ProfileMapper.map(answers)
    reference = _reference(params)
    if reference:
        params = ProfileMapper.map(answers, reference=reference)
    flags = ProfileMapper.flags(answers, params)
    return {
        **params.as_dict(),
        "flags": [asdict(f) for f in flags],
        "explanation": ProfileMapper.explain(params),
        "missing": ProfileMapper.validate(answers),
    }


class QuestionnaireView(APIView):
    def get(self, request: Request) -> Response:
        return Response(_questionnaire_payload())


class ProfileDraftView(APIView):
    def get(self, request: Request) -> Response:
        draft = ProfileDraftService.get(request.user)
        if draft is None:
            return Response(status=status.HTTP_204_NO_CONTENT)
        return Response(
            {
                "answers": draft.answers,
                "block": draft.block,
                "questionnaire_version": draft.questionnaire_version,
                "updated_at": draft.updated_at,
            }
        )

    def put(self, request: Request) -> Response:
        serializer = ProfileDraftSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        draft = ProfileDraftService.put(
            request.user, serializer.validated_data["answers"], serializer.validated_data["block"]
        )
        return Response({"block": draft.block, "updated_at": draft.updated_at})

    def delete(self, request: Request) -> Response:
        ProfileDraftService.delete(request.user)
        return Response(status=status.HTTP_204_NO_CONTENT)


class ProfileView(APIView):
    def get(self, request: Request) -> Response:
        profile = ProfileService.current(request.user)
        if profile is None:
            return Response(
                {"error": _("The profile is not filled in yet.")}, status=status.HTTP_404_NOT_FOUND
            )
        return Response(ProfileVersionSerializer(profile).data)

    def post(self, request: Request) -> Response:
        serializer = ProfileSubmitSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        answers = serializer.validated_data["answers"]
        errors = ProfileMapper.validate(answers)
        if errors:
            return Response(
                {"error": errors[0], "errors": errors}, status=status.HTTP_400_BAD_REQUEST
            )
        params = ProfileMapper.map(answers)
        try:
            profile = ProfileService().create_version(
                request.user,
                answers,
                accepted_flags=serializer.validated_data["accepted_flags"],
                reference=_reference(params),
                derived_from=ProfileService.current(request.user),
            )
        except ProfileBlockedError as exc:
            return Response(
                {
                    "error": str(exc),
                    "code": "flags_pending",
                    "flags": [asdict(f) for f in exc.flags],
                },
                status=status.HTTP_400_BAD_REQUEST,
            )
        except ValueError as exc:
            return Response({"error": str(exc)}, status=status.HTTP_400_BAD_REQUEST)
        return Response(ProfileVersionSerializer(profile).data, status=status.HTTP_201_CREATED)


class ProfilePreviewView(APIView):
    """Map answers without saving — the «ось як я вас зрозуміла» card and per-block defaults."""

    def post(self, request: Request) -> Response:
        serializer = ProfileSubmitSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        return Response(_derive(serializer.validated_data["answers"]))


class ProfileVersionsView(APIView):
    def get(self, request: Request) -> Response:
        versions = list(request.user.profile_versions.order_by("-version"))
        previous = {
            current.id: versions[i + 1] if i + 1 < len(versions) else None
            for i, current in enumerate(versions)
        }
        counts: dict = {}
        for row in (
            ProposalVersion.objects.filter(profile_version__in=versions)
            .values("profile_version_id")
            .annotate(n=Count("id"))
        ):
            counts[row["profile_version_id"]] = {"total": row["n"], "stale": 0}
        latest = versions[0].id if versions else None
        for pid, entry in counts.items():
            if pid != latest:
                entry["stale"] = entry["total"]
        return Response(
            ProfileVersionSerializer(
                versions, many=True, context={"previous": previous, "proposal_counts": counts}
            ).data
        )


class ProfileComplianceView(APIView):
    def get(self, request: Request) -> Response:
        profile = ProfileService.current(request.user)
        if profile is None:
            return Response({"error": _("The profile is not filled in yet.")}, status=404)
        try:
            portfolio = Portfolio.objects.filter(
                owner=request.user, id=request.query_params.get("portfolio")
            ).first()
        except (ValueError, ValidationError):
            portfolio = None
        if portfolio is None:
            return Response({"error": _("Portfolio not found.")}, status=404)
        used = portfolio.profile_version or profile
        rows = ComplianceService.rows(portfolio, used)
        return Response(
            {
                "portfolio": str(portfolio.id),
                "profile_version": used.version,
                "is_current": used.id == profile.id,
                "rows": ComplianceService.as_dicts(rows),
                "breaches": len(ComplianceService.breaches(rows)),
            }
        )


class ProfileOutcomesView(APIView):
    """Historical illustration of a constraint set (no forecast, see the notes field)."""

    def get(self, request: Request) -> Response:
        q = request.query_params

        def num(name: str, default: float, lo: float, hi: float) -> float:
            try:
                value = float(q.get(name, default))
            except (TypeError, ValueError):
                value = default
            return min(max(value, lo), hi)

        def csv(name: str) -> list[str]:
            raw = q.get(name, "")
            return [x for x in raw.split(",") if x]

        payload = OutcomesService.compute(
            max_asset_weight=num("cap", 0.15, 0.01, 1.0),
            max_sector_weight=num("sector_cap", 1.0, 0.05, 1.0),
            min_cash=num("min_cash", 0.0, 0.0, 0.9),
            excluded_sectors=csv("exclude_sectors"),
            excluded_industries=csv("exclude_industries"),
            excluded_tickers=csv("exclude_tickers"),
        )
        if payload is None:
            return Response(
                {"error": _("Not enough price history for the illustration.")}, status=404
            )
        return Response(payload)
