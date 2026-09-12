from datetime import date

from django.db.models import Count, Max
from django.shortcuts import get_object_or_404
from rest_framework import status
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.assistant.models import ChatSession
from apps.assistant.serializers import AskSerializer, ChatMessageSerializer, ChatSessionSerializer
from apps.assistant.services import ChatService
from apps.portfolios.services import PortfolioService


def _sessions_for(user):
    return (
        ChatSession.objects.filter(user=user)
        .select_related("portfolio")
        .annotate(message_count=Count("messages"), last_message_at=Max("messages__created_at"))
    )


class SessionView(APIView):
    """``GET ?portfolio=<id>`` → the user's sessions (newest first).

    ``POST {portfolio_id?, as_of?, new?}`` → the session for that context; ``new: true``
    always starts a fresh conversation instead of resuming the latest one.
    """

    def get(self, request: Request) -> Response:
        sessions = _sessions_for(request.user)
        if request.query_params.get("portfolio"):
            sessions = sessions.filter(portfolio_id=request.query_params["portfolio"])
        return Response(
            ChatSessionSerializer(sessions.order_by("-updated_at")[:50], many=True).data
        )

    def post(self, request: Request) -> Response:
        portfolio = None
        if request.data.get("portfolio_id"):
            portfolio = get_object_or_404(
                PortfolioService.for_user(request.user), pk=request.data["portfolio_id"]
            )
        as_of = date.fromisoformat(request.data["as_of"]) if request.data.get("as_of") else None
        if request.data.get("new"):
            session = ChatService.create_session(request.user, portfolio, as_of)
        else:
            session = ChatService.get_or_create_session(request.user, portfolio, as_of)
        session = _sessions_for(request.user).get(pk=session.pk)
        return Response(ChatSessionSerializer(session).data)


class SessionDetailView(APIView):
    def delete(self, request: Request, session_id) -> Response:
        session = get_object_or_404(ChatSession, id=session_id, user=request.user)
        session.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


class MessagesView(APIView):
    def get(self, request: Request, session_id) -> Response:
        session = get_object_or_404(ChatSession, id=session_id, user=request.user)
        return Response(ChatMessageSerializer(session.messages.all(), many=True).data)

    def post(self, request: Request, session_id) -> Response:
        session = get_object_or_404(
            ChatSession.objects.select_related("portfolio", "user"),
            id=session_id,
            user=request.user,
        )
        serializer = AskSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        message, error = ChatService().ask(session, serializer.validated_data["text"])
        if message is None:
            return Response({"error": error}, status=status.HTTP_503_SERVICE_UNAVAILABLE)
        return Response(ChatMessageSerializer(message).data, status=status.HTTP_201_CREATED)

    def delete(self, request: Request, session_id) -> Response:
        """Clear the conversation but keep the session (its context stays the same)."""
        session = get_object_or_404(ChatSession, id=session_id, user=request.user)
        session.messages.all().delete()
        session.title = ""
        session.save(update_fields=["title", "updated_at"])
        return Response(status=status.HTTP_204_NO_CONTENT)
