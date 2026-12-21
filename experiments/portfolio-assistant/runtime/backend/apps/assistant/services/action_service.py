"""Lifecycle of a prepared action: prepare → confirm → execute (→ finish) / cancel / expire.

The confirmation is a user action on an immutable argument set: the client echoes the
``args_hash`` rendered on the card, and only a match executes. Execution is deterministic
service code; the narrative sentence is produced afterwards and can never block it.
"""

import logging
from datetime import timedelta
from typing import Any

from django.conf import settings
from django.db import transaction
from django.utils import timezone, translation

from apps.assistant import blocks as bb
from apps.assistant.models import AssistantAction, ChatMessage, ChatSession, canonical_args_hash
from apps.assistant.tools.base import Execution, Preview, ToolContext, ToolError, ToolSpec

logger = logging.getLogger(__name__)

ACTION_TTL = timedelta(minutes=15)
CONFIRMATIONS_PER_HOUR = 10


class ActionService:
    # --- prepare --------------------------------------------------------------------------

    def prepare(self, ctx: ToolContext, spec: ToolSpec, args, preview: Preview) -> AssistantAction:
        """Store the dry run as a pending action; an older pending action is superseded."""
        normalized = preview.for_model.get("normalized") or args.model_dump(mode="json")
        if "mode" in preview.for_model:
            normalized = {**normalized, "mode": preview.for_model["mode"]}
        stale = list(
            AssistantAction.objects.filter(
                session=ctx.session, status=AssistantAction.Status.PENDING
            ).select_related("message")
        )
        for previous in stale:
            previous.status = AssistantAction.Status.SUPERSEDED
            previous.finished_at = timezone.now()
            previous.save(update_fields=["status", "finished_at"])
            self._sync_block_status(previous)
        return AssistantAction.objects.create(
            session=ctx.session,
            user=ctx.user,
            portfolio=ctx.portfolio,
            tool=spec.name,
            args=normalized,
            args_hash=canonical_args_hash(normalized),
            preview={
                "title_key": preview.title_key,
                "params": preview.params,
                "preview": preview.preview,
                "blockers": preview.blockers,
                "raw_args": args.model_dump(mode="json"),
                "language": ctx.language,
            },
            risk=preview.risk,
            expires_at=timezone.now() + ACTION_TTL,
        )

    # --- confirm --------------------------------------------------------------------------

    def confirm(
        self,
        action: AssistantAction,
        *,
        args_hash: str,
        ack: bool = False,
        idempotency_key: str = "",
    ) -> tuple[dict[str, Any] | None, str]:
        """Execute a pending action. Returns ``(payload, error_code)``; codes map to HTTP 409/429."""
        from apps.assistant import tools as registry

        self.expire_pending(action.session)
        action.refresh_from_db()
        if action.status != AssistantAction.Status.PENDING:
            return None, f"action_{action.status}"
        if action.args_hash != args_hash:
            return None, "action_args_mismatch"
        if action.risk == "high" and not ack:
            return None, "action_ack_required"
        if action.preview.get("blockers"):
            return None, "action_blocked"
        if self._confirmations_last_hour(action.user) >= CONFIRMATIONS_PER_HOUR:
            return None, "rate_limited"
        spec = registry.get(action.tool)
        if spec is None or spec.execute is None:
            return None, "action_unknown_tool"
        ctx = self._context(action)
        try:
            args = spec.validate(action.preview.get("raw_args", {}))
        except ToolError as exc:
            return self._fail(action, exc.message), ""
        with transaction.atomic():
            try:
                execution = spec.execute(ctx, args, action.args)
            except ToolError as exc:
                execution = Execution("failed", {}, error=exc.message)
            except Exception:  # noqa: BLE001 - recorded on the action, never lost
                logger.exception("action %s execution failed", action.id)
                execution = Execution("failed", {}, error="execution failed")
            action.confirmed_at = timezone.now()
            action.idempotency_key = idempotency_key[:64]
            if execution.status == "failed":
                return self._fail(action, execution.error), ""
            if execution.status == "running":
                action.status = AssistantAction.Status.RUNNING
                action.result = execution.result
                action.save(update_fields=["status", "result", "confirmed_at", "idempotency_key"])
                if execution.task_signature is not None:
                    from apps.assistant.tasks import finish_action

                    chain = execution.task_signature | finish_action.si(str(action.id))
                    transaction.on_commit(chain.apply_async)
                return {"action": action, "messages": []}, ""
            message = self._complete(action, execution)
        return {"action": action, "messages": [message]}, ""

    def finish(self, action: AssistantAction) -> ChatMessage | None:
        """Second half of an asynchronous action (called by the Celery task)."""
        from apps.assistant import tools as registry

        finisher = registry.FINISHERS.get(action.tool)
        if finisher is None or action.status != AssistantAction.Status.RUNNING:
            return None
        ctx = self._context(action)
        language = action.preview.get("language") or getattr(action.user, "language", "") or "en"
        with translation.override(language if language in ("en", "uk") else "en"):
            try:
                execution = finisher(ctx, action.result)
            except Exception:  # noqa: BLE001
                logger.exception("action %s finish failed", action.id)
                execution = Execution("failed", action.result, error="finish failed")
            if execution.status == "failed":
                self._fail(action, execution.error)
                return self._append_message(
                    action, [bb.notice("action_failed", "error", {"error": execution.error})], ""
                )
            return self._complete(action, execution)

    # --- cancel / expire ------------------------------------------------------------------

    def cancel(self, action: AssistantAction) -> AssistantAction:
        if action.status == AssistantAction.Status.PENDING:
            action.status = AssistantAction.Status.CANCELLED
            action.finished_at = timezone.now()
            action.save(update_fields=["status", "finished_at"])
            self._sync_block_status(action)
        return action

    @staticmethod
    def expire_pending(session: ChatSession) -> int:
        expired = AssistantAction.objects.filter(
            session=session, status=AssistantAction.Status.PENDING, expires_at__lte=timezone.now()
        )
        ids = list(expired.values_list("id", flat=True))
        count = expired.update(status=AssistantAction.Status.EXPIRED, finished_at=timezone.now())
        for action in AssistantAction.objects.filter(id__in=ids).select_related("message"):
            ActionService._sync_block_status(action)
        return count

    # --- internals ------------------------------------------------------------------------

    @staticmethod
    def _context(action: AssistantAction) -> ToolContext:
        return ToolContext(
            user=action.user,
            session=action.session,
            portfolio=action.portfolio,
            as_of=action.session.as_of,
            language=(getattr(action.user, "language", "") or "en")[:2],
            money_scope=settings.ASSISTANT_MONEY_SCOPE,
        )

    @staticmethod
    def _confirmations_last_hour(user) -> int:
        return AssistantAction.objects.filter(
            user=user, confirmed_at__gte=timezone.now() - timedelta(hours=1)
        ).count()

    def _fail(self, action: AssistantAction, error: str) -> dict[str, Any]:
        action.status = AssistantAction.Status.FAILED
        action.error = error or "failed"
        action.finished_at = timezone.now()
        action.save(
            update_fields=["status", "error", "finished_at", "confirmed_at", "idempotency_key"]
        )
        self._sync_block_status(action)
        message = self._append_message(
            action, [bb.notice("action_failed", "error", {"error": action.error})], ""
        )
        return {"action": action, "messages": [message]}

    def _complete(self, action: AssistantAction, execution: Execution) -> ChatMessage:
        from apps.assistant.services.interpreter import Interpreter

        action.status = AssistantAction.Status.EXECUTED
        action.result = execution.result
        action.finished_at = timezone.now()
        action.save(
            update_fields=["status", "result", "finished_at", "confirmed_at", "idempotency_key"]
        )
        self._sync_block_status(action)
        narrative = Interpreter().narrate(action, execution.result)
        return self._append_message(action, execution.blocks, narrative)

    @staticmethod
    def _append_message(action: AssistantAction, blocks: list[dict], text: str) -> ChatMessage:
        rendered = ([bb.text(text)] if text else []) + blocks
        message = ChatMessage.objects.create(
            session=action.session,
            role=ChatMessage.Role.ASSISTANT,
            text=text,
            blocks=bb.assign_ids(rendered),
            model=settings.LLM_ASSISTANT_MODEL,
            context_digest="action",
        )
        action.session.save(update_fields=["updated_at"])
        return message

    @staticmethod
    def _sync_block_status(action: AssistantAction) -> None:
        """Mirror the action's status into the pending_action block of its message."""
        message = action.message
        if message is None:
            return
        changed = False
        for block in message.blocks:
            if block.get("type") == "pending_action" and block["data"].get("action_id") == str(
                action.id
            ):
                block["data"]["status"] = action.status
                block["data"]["high_risk_ack"] = False
                changed = True
        if changed:
            message.save(update_fields=["blocks"])
