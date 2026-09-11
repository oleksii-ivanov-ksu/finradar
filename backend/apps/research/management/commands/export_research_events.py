"""Export the interaction log as CSV (pseudonymous) for the user study analysis."""

import csv
import json
import sys

from django.core.management.base import BaseCommand

from apps.research.models import InteractionEvent


class Command(BaseCommand):
    help = "Write interaction events as CSV to stdout or --out"

    def add_arguments(self, parser):
        parser.add_argument("--out", default="-")
        parser.add_argument("--experiment", default=None)

    def handle(self, *args, **options):
        queryset = InteractionEvent.objects.order_by("created_at")
        if options["experiment"]:
            queryset = queryset.filter(experiment=options["experiment"])
        handle = (
            sys.stdout
            if options["out"] == "-"
            else open(options["out"], "w", newline="", encoding="utf-8")  # noqa: SIM115
        )  # noqa: SIM115
        writer = csv.writer(handle)
        writer.writerow(
            [
                "created_at",
                "client_time",
                "research_id",
                "action",
                "experiment",
                "condition_id",
                "scenario_id",
                "ui_version",
                "payload",
            ]
        )
        for e in queryset.iterator():
            writer.writerow(
                [
                    e.created_at.isoformat(),
                    e.client_time.isoformat() if e.client_time else "",
                    e.research_id,
                    e.action,
                    e.experiment,
                    e.condition_id,
                    e.scenario_id,
                    e.ui_version,
                    json.dumps(e.payload, ensure_ascii=False),
                ]
            )
        if handle is not sys.stdout:
            handle.close()
            self.stdout.write(
                self.style.SUCCESS(f"written {queryset.count()} events to {options['out']}")
            )
