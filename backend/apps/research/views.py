"""Consent-gated research events. Without consent the endpoint accepts and discards
(so the UI never has to branch), and reports ``stored: 0``."""

from rest_framework import status
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.research.models import InteractionEvent, research_id_for
from apps.research.serializers import EventBatchSerializer

_FORBIDDEN_KEYS = {
    "email",
    "name",
    "display_name",
    "password",
    "token",
    "amount",
    "cash",
    "price",
    "note",
}


def _scrub(payload: dict) -> dict:
    return {k: v for k, v in payload.items() if k.lower() not in _FORBIDDEN_KEYS}


class EventBatchView(APIView):
    def post(self, request: Request) -> Response:
        serializer = EventBatchSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        if not request.user.research_consent:
            return Response({"stored": 0, "consent": False}, status=status.HTTP_202_ACCEPTED)
        rid = research_id_for(request.user)
        rows = [
            InteractionEvent(research_id=rid, **{**e, "payload": _scrub(e["payload"])})
            for e in serializer.validated_data["events"]
        ]
        InteractionEvent.objects.bulk_create(rows)
        return Response({"stored": len(rows), "consent": True}, status=status.HTTP_202_ACCEPTED)
