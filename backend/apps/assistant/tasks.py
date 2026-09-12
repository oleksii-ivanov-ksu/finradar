"""Assistant background work: finishing asynchronous actions (queue ``default``)."""

import logging

from celery import shared_task

from apps.assistant.models import AssistantAction
from apps.assistant.services.action_service import ActionService

logger = logging.getLogger(__name__)


@shared_task(name="assistant.finish_action")
def finish_action(action_id: str) -> str:
    """Append the result message of an action whose job (e.g. a proposal) has finished."""
    action = (
        AssistantAction.objects.select_related("session", "user", "portfolio", "message")
        .filter(id=action_id)
        .first()
    )
    if action is None:
        return "missing"
    message = ActionService().finish(action)
    return "ok" if message is not None else "skipped"
