"""Celery tasks of the operator backfill (queue ``ingest``).

``run_backfill`` plans the steps and queues one ``run_backfill_step`` per step; the step
task retries provider rate limits / server errors and transient LLM failures with a
backoff, records the outcome on the ``BackfillStep`` row and lets the service close the run.
"""

import logging

from celery import shared_task
from django.utils import timezone

from apps.ingest.models import BackfillRun, BackfillStep
from apps.ingest.services import BackfillService, StepOutcome
from finradar_core.data import FMPRateLimitedError, FMPServerError

logger = logging.getLogger(__name__)

MAX_ATTEMPTS = 3
RETRY_COUNTDOWN = 120


@shared_task(name="ingest.run_backfill")
def run_backfill(run_id: str) -> int:
    """Plan a pending run and queue its steps. Returns the number of steps queued."""
    run = BackfillRun.objects.filter(id=run_id).first()
    if run is None or run.status not in (BackfillRun.Status.PENDING, BackfillRun.Status.RUNNING):
        return 0
    steps = BackfillService().plan(run)
    for step in steps:
        run_backfill_step.delay(str(step.id))
    if not steps:
        BackfillService.finish_if_complete(run.id)
    logger.info("backfill planned", extra={"run": run_id, "steps": len(steps)})
    return len(steps)


@shared_task(name="ingest.run_backfill_step", bind=True, max_retries=MAX_ATTEMPTS - 1)
def run_backfill_step(self, step_id: str) -> str:
    step = BackfillStep.objects.select_related("run", "instrument").filter(id=step_id).first()
    if step is None:
        return "missing"
    if step.run.status != BackfillRun.Status.RUNNING or step.is_finished:
        return _skip(step)
    step.status = BackfillStep.Status.RUNNING
    step.attempts += 1
    step.started_at = step.started_at or timezone.now()
    step.save(update_fields=["status", "attempts", "started_at", "updated_at"])
    service = BackfillService()
    try:
        outcome = service.execute(step)
    except (FMPRateLimitedError, FMPServerError) as exc:
        return _retry_or_fail(self, step, f"{type(exc).__name__}: {exc}")
    except Exception as exc:  # noqa: BLE001 - any programming error must land on the row
        logger.exception("backfill step crashed", extra={"step": step_id})
        service.record(step, BackfillStep.Status.FAILED, _crash(f"{type(exc).__name__}: {exc}"))
        return "failed"
    if outcome.error and outcome.transient:
        return _retry_or_fail(self, step, outcome.error, outcome)
    status = BackfillStep.Status.FAILED if outcome.error else BackfillStep.Status.DONE
    service.record(step, status, outcome)
    return status


def _skip(step: BackfillStep) -> str:
    if not step.is_finished:
        BackfillService.record(step, BackfillStep.Status.SKIPPED, StepOutcome())
    return "skipped"


def _crash(message: str) -> StepOutcome:
    return StepOutcome(error=message, lines=[message])


def _retry_or_fail(task, step: BackfillStep, error: str, outcome: StepOutcome | None = None) -> str:
    outcome = outcome or StepOutcome(lines=[error])
    outcome.error = error
    if task.request.retries < task.max_retries:
        BackfillService.record(step, BackfillStep.Status.RETRYING, outcome)
        raise task.retry(countdown=RETRY_COUNTDOWN * (2**task.request.retries))
    BackfillService.record(step, BackfillStep.Status.FAILED, outcome)
    return "failed"
