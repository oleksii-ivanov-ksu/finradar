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
    ("market: exchange status", "market.sync_market_hours", "{}", ("*/5", "*", "*")),
    ("market: exchange holidays", "market.sync_exchange_holidays", "{}", ("15", "4", "mon")),
    ("market: quotes", "market.sync_quotes", "{}", ("*/15", "13-21", "mon-fri")),
    ("market: rates + sectors", "market.sync_macro", "{}", ("15", "22", "mon-fri")),
    ("market: macro full refresh", "market.sync_macro", '{"full": true}', ("45", "3", "sun")),
    ("market: calendar feeds", "market.sync_calendar_feeds", "{}", ("0", "5", "*")),
    ("market: universe hygiene", "market.universe_hygiene", "{}", ("30", "4", "mon")),
    ("market: news feed", "market.sync_news_latest", "{}", ("*/15", "*", "*")),
    ("market: prune news", "market.prune_news", "{}", ("0", "1", "sun")),
    # the living demo portfolio: cash every day, the method on weekdays after the price
    # sync, one company swapped on Mondays
    ("demo: daily deposit", "portfolios.demo_deposit", "{}", ("0", "12", "*")),
    ("demo: rebalance", "portfolios.demo_rebalance", "{}", ("15", "23", "tue-fri")),
    (
        "demo: swap + rebalance",
        "portfolios.demo_rebalance",
        '{"rotate": true}',
        ("15", "23", "mon"),
    ),
    (
        "market: company news",
        "market.sync_company_data_all",
        '{"parts": "news"}',
        ("0", "*/6", "*"),
    ),
    (
        "market: company insiders",
        "market.sync_company_data_all",
        '{"parts": "insiders"}',
        ("30", "6", "*"),
    ),
    (
        "market: company metrics",
        "market.sync_company_data_all",
        '{"parts": "snapshot"}',
        ("0", "2", "*"),
    ),
    (
        "market: company history + segments",
        "market.sync_company_data_all",
        '{"parts": "history"}',
        ("0", "3", "sat"),
    ),
    (
        "market: company segments",
        "market.sync_company_data_all",
        '{"parts": "segments"}',
        ("30", "3", "sat"),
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
