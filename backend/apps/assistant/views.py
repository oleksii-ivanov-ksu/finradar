from datetime import date

from django.shortcuts import get_object_or_404
from rest_framework import status
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.assistant.models import ChatSession
from apps.assistant.serializers import AskSerializer, ChatMessageSerializer, ChatSessionSerializer
from apps.assistant.services import ChatService
from apps.portfolios.services import PortfolioService


class SessionView(APIView):
    """``POST {portfolio_id?, as_of?}`` → the session for that context (created if needed)."""

    def post(self, request: Request) -> Response:
        portfolio = None
        if request.data.get("portfolio_id"):
            portfolio = get_object_or_404(
                PortfolioService.for_user(request.user), pk=request.data["portfolio_id"]
            )
        as_of = date.fromisoformat(request.data["as_of"]) if request.data.get("as_of") else None
        session = ChatService.get_or_create_session(request.user, portfolio, as_of)
        return Response(ChatSessionSerializer(session).data)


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
