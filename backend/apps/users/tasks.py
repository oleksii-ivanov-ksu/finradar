"""Housekeeping for accounts (beat schedule in ``setup_periodic_tasks``)."""

import logging

from celery import shared_task
from django.conf import settings

from apps.users.services import AccountDeletionService

logger = logging.getLogger(__name__)


@shared_task(name="users.purge_demo_accounts")
def purge_demo_accounts(older_than_days: int | None = None) -> int:
    """Delete throw-away demo accounts (and everything linked to them) older than N days."""
    days = older_than_days if older_than_days is not None else settings.DEMO_ACCOUNT_TTL_DAYS
    reports = AccountDeletionService().purge_demo_users(days)
    logger.info("purged %d demo account(s) older than %d days", len(reports), days)
    return len(reports)
