from datetime import date

from django.db.models import Count, Max
from django.shortcuts import get_object_or_404
from django.utils import timezone
from django.utils.translation import gettext_lazy as _
from rest_framework import status
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView

from apps.assistant.models import AssistantAction, ChatSession
from apps.assistant.serializers import (
    AskSerializer,
    AssistantActionSerializer,
    ChatMessageSerializer,
    ChatSessionSerializer,
    ConfirmSerializer,
    SessionPatchSerializer,
)
from apps.assistant.services import ActionService, AssistantQuota, ChatService
from apps.portfolios.services import PortfolioService
from core import idempotency

_CONFIRM_ERRORS = {
    "action_args_mismatch": (
        status.HTTP_409_CONFLICT,
        _("The action changed; please review it again."),
    ),
    "action_ack_required": (status.HTTP_409_CONFLICT, _("Please acknowledge this action first.")),
    "action_blocked": (status.HTTP_409_CONFLICT, _("This action cannot be executed now.")),
    "rate_limited": (status.HTTP_429_TOO_MANY_REQUESTS, _("Too many confirmations; try later.")),
    "action_unknown_tool": (status.HTTP_409_CONFLICT, _("This action is no longer supported.")),
}
_NOT_PENDING = _("This action is no longer pending.")
_QUOTA_MESSAGES = {
    "minute": _("Too many questions in a row. You can ask again in %(seconds)s s."),
    "week": _("The weekly limit of %(limit)s questions is used up. You can ask again on %(date)s."),
}


def _quota_error(state) -> Response:
    window = state.exhausted
    params = {
        "seconds": window.retry_after,
        "limit": window.limit,
        "date": window.reset_at.astimezone(timezone.get_current_timezone()).strftime(
            "%d.%m.%Y %H:%M"
        ),
    }
    body = {
        "error": str(_QUOTA_MESSAGES[window.scope]) % params,
        "code": "rate_limited",
        "quota": state.as_dict(),
    }
    return Response(
        body,
        status=status.HTTP_429_TOO_MANY_REQUESTS,
        headers={"Retry-After": str(window.retry_after)},
    )


def _sessions_for(user):
    return (
        ChatSession.objects.filter(user=user)
        .select_related("portfolio")
        .annotate(message_count=Count("messages"), last_message_at=Max("messages__created_at"))
    )


def _session(request: Request, session_id) -> ChatSession:
    return get_object_or_404(
        ChatSession.objects.select_related("portfolio", "user"), id=session_id, user=request.user
    )


class SessionView(APIView):
    """``GET ?portfolio=<id>`` → the user's sessions (newest first).

    ``POST {portfolio_id?, as_of?, new?}`` → the session for that context; ``new: true``
    always starts a fresh conversation instead of resuming the latest one.
    """

    def get(self, request: Request) -> Response:
        """``?portfolio=&limit=&offset=`` — a page of sessions; ``X-Total-Count`` carries the total."""
        sessions = _sessions_for(request.user)
        if request.query_params.get("portfolio"):
            sessions = sessions.filter(portfolio_id=request.query_params["portfolio"])
        try:
            limit = max(1, min(int(request.query_params.get("limit", 50)), 50))
            offset = max(0, int(request.query_params.get("offset", 0)))
        except ValueError:
            limit, offset = 50, 0
        total = sessions.count()
        page = sessions.order_by("-updated_at")[offset : offset + limit]
        return Response(
            ChatSessionSerializer(page, many=True).data,
            headers={"X-Total-Count": str(total)},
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
    def get(self, request: Request, session_id) -> Response:
        session = get_object_or_404(_sessions_for(request.user), pk=session_id)
        return Response(ChatSessionSerializer(session).data)

    def patch(self, request: Request, session_id) -> Response:
        """Let the topbar portfolio / as-of switch update an open chat in place."""
        session = _session(request, session_id)
        serializer = SessionPatchSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        if "portfolio_id" in data:
            session.portfolio = (
                get_object_or_404(PortfolioService.for_user(request.user), pk=data["portfolio_id"])
                if data["portfolio_id"]
                else None
            )
        if "as_of" in data:
            session.as_of = data["as_of"]
        session.save(update_fields=["portfolio", "as_of", "updated_at"])
        session = _sessions_for(request.user).get(pk=session.pk)
        return Response(ChatSessionSerializer(session).data)

    def delete(self, request: Request, session_id) -> Response:
        session = get_object_or_404(ChatSession, id=session_id, user=request.user)
        session.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


class QuotaView(APIView):
    """How many questions the person may still ask this minute / this week."""

    def get(self, request: Request) -> Response:
        return Response(AssistantQuota().state(request.user).as_dict())


class MessagesView(APIView):
    def get(self, request: Request, session_id) -> Response:
        """``?after=<message_id>`` returns only the messages appended after that one."""
        session = get_object_or_404(ChatSession, id=session_id, user=request.user)
        ActionService.expire_pending(session)
        messages = session.messages.all()
        after = request.query_params.get("after")
        if after:
            anchor = session.messages.filter(id=after).first()
            if anchor is not None:
                messages = messages.filter(created_at__gt=anchor.created_at)
        return Response(ChatMessageSerializer(messages, many=True).data)

    def post(self, request: Request, session_id) -> Response:
        session = _session(request, session_id)
        serializer = AskSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        quota = AssistantQuota()
        allowed, state = quota.consume(request.user)
        if not allowed:
            return _quota_error(state)
        message, error = ChatService().ask(session, serializer.validated_data["text"])
        if message is None:
            quota.refund(request.user)
            return Response({"error": error}, status=status.HTTP_503_SERVICE_UNAVAILABLE)
        return Response(
            ChatMessageSerializer(message).data,
            status=status.HTTP_201_CREATED,
            headers={"X-Sofia-Remaining-Week": str(state.week.remaining)},
        )

    def delete(self, request: Request, session_id) -> Response:
        """Clear the conversation but keep the session (its context stays the same)."""
        session = get_object_or_404(ChatSession, id=session_id, user=request.user)
        session.messages.all().delete()
        session.actions.filter(status=AssistantAction.Status.PENDING).update(
            status=AssistantAction.Status.CANCELLED
        )
        session.title = ""
        session.save(update_fields=["title", "updated_at"])
        return Response(status=status.HTTP_204_NO_CONTENT)


def _action(request: Request, session_id, action_id) -> AssistantAction:
    return get_object_or_404(
        AssistantAction.objects.select_related("session", "user", "portfolio", "message"),
        id=action_id,
        session_id=session_id,
        user=request.user,
    )


class ActionListView(APIView):
    def get(self, request: Request, session_id) -> Response:
        session = get_object_or_404(ChatSession, id=session_id, user=request.user)
        ActionService.expire_pending(session)
        actions = session.actions.all()
        if request.query_params.get("status"):
            actions = actions.filter(status=request.query_params["status"])
        return Response(AssistantActionSerializer(actions[:50], many=True).data)


class ActionDetailView(APIView):
    def get(self, request: Request, session_id, action_id) -> Response:
        action = _action(request, session_id, action_id)
        if action.is_expired:
            ActionService.expire_pending(action.session)
            action.refresh_from_db()
        return Response(AssistantActionSerializer(action).data)


class ActionConfirmView(APIView):
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "assistant_confirm"

    def post(self, request: Request, session_id, action_id) -> Response:
        key = request.headers.get("Idempotency-Key")
        cached = idempotency.get(request.user.id, key)
        if cached is not None:
            return Response(cached, status=cached.get("_status", 200))
        action = _action(request, session_id, action_id)
        serializer = ConfirmSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        payload, code = ActionService().confirm(
            action,
            args_hash=serializer.validated_data["args_hash"],
            ack=serializer.validated_data["ack"],
            idempotency_key=key or "",
        )
        if payload is None:
            http, text = _CONFIRM_ERRORS.get(code, (status.HTTP_409_CONFLICT, _NOT_PENDING))
            return Response(
                {
                    "error": str(text),
                    "code": code,
                    "action": AssistantActionSerializer(action).data,
                },
                status=http,
            )
        body = {
            "action": AssistantActionSerializer(payload["action"]).data,
            "messages": ChatMessageSerializer(payload["messages"], many=True).data,
        }
        http = (
            status.HTTP_202_ACCEPTED
            if payload["action"].status == AssistantAction.Status.RUNNING
            else status.HTTP_200_OK
        )
        idempotency.store(request.user.id, key, {**body, "_status": http})
        return Response(body, status=http)


class ActionCancelView(APIView):
    def post(self, request: Request, session_id, action_id) -> Response:
        action = ActionService().cancel(_action(request, session_id, action_id))
        return Response({"action": AssistantActionSerializer(action).data})
