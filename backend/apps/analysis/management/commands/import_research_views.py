from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

from apps.analysis.services import CorpusViewImporter
from apps.market.models import DataSource, Instrument


class Command(BaseCommand):
    help = "Import one-stage views from the research corpus (data/v2/views_singlestage)"

    def add_arguments(self, parser):
        parser.add_argument("--tickers", nargs="*")
        parser.add_argument(
            "--root", default=str(Path(settings.RESEARCH_DATA_DIR) / "v2" / "views_singlestage")
        )
        parser.add_argument("--no-reground", action="store_true")
        parser.add_argument(
            "--force", action="store_true", help="Delete existing corpus views of the ticker first"
        )

    def handle(self, *args, **options):
        root = Path(options["root"])
        if not root.exists():
            raise CommandError(f"{root} not found — mount the research corpus (RESEARCH_DATA_DIR)")
        importer = CorpusViewImporter(root)
        tickers = (
            [t.upper() for t in options["tickers"]]
            if options["tickers"]
            else sorted(p.name for p in root.iterdir() if p.is_dir())
        )
        total = 0
        for ticker in tickers:
            instrument = Instrument.objects.filter(ticker=ticker).first()
            if instrument is None:
                self.stdout.write(self.style.WARNING(f"{ticker}: no instrument"))
                continue
            if options["force"]:
                instrument.views.filter(source=DataSource.RESEARCH_CORPUS).delete()
            count = importer.import_instrument(instrument, reground=not options["no_reground"])
            total += count
            self.stdout.write(f"{ticker}: {count} views")
        self.stdout.write(self.style.SUCCESS(f"imported {total} views"))
