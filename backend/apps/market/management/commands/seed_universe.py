from pathlib import Path

from django.core.management.base import BaseCommand

from apps.market.services import InstrumentService
from apps.market.services.instrument_service import DEFAULT_UNIVERSE_FILE


class Command(BaseCommand):
    help = (
        "Create/update instruments and the default universe from config/data/universe_default.json"
    )

    def add_arguments(self, parser):
        parser.add_argument("--file", default=str(DEFAULT_UNIVERSE_FILE))

    def handle(self, *args, **options):
        universe = InstrumentService().seed_universe(Path(options["file"]))
        self.stdout.write(
            self.style.SUCCESS(f"{universe}: {universe.instruments.count()} instruments")
        )
