"""Idempotently register the Celery beat schedule in the database scheduler."""

from django.core.management.base import BaseCommand
from django_celery_beat.models import CrontabSchedule, PeriodicTask

SCHEDULE = [
    # name, task, kwargs, crontab (minute, hour, day_of_week)
    ("market: daily instrument list", "market.sync_instrument_list", "{}", ("0", "6", "*")),
    (
        "market: daily prices + filings",
        "market.sync_universe",
        '{"kind": "daily"}',
        ("30", "22", "mon-fri"),
    ),
    (
        "market: weekly profiles + fundamentals",
        "market.sync_universe",
        '{"kind": "weekly"}',
        ("0", "3", "sun"),
    ),
]


class Command(BaseCommand):
    help = "Create or update the periodic tasks used by Celery beat"

    def handle(self, *args, **options):
        for name, task, kwargs, (minute, hour, dow) in SCHEDULE:
            crontab, _ = CrontabSchedule.objects.get_or_create(
                minute=minute, hour=hour, day_of_week=dow, timezone="UTC"
            )
            PeriodicTask.objects.update_or_create(
                name=name,
                defaults={"task": task, "kwargs": kwargs, "crontab": crontab, "enabled": True},
            )
            self.stdout.write(f"{name}: {task} {kwargs} @ {minute} {hour} * * {dow}")
        self.stdout.write(self.style.SUCCESS("periodic tasks ready"))
