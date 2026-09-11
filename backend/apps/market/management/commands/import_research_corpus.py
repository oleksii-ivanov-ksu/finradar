"""Hybrid mode: load the research corpus (prices, fundamentals, filings) into the DB.

Expects the corpus ``data/`` directory mounted at ``settings.RESEARCH_DATA_DIR``
(``RESEARCH_DATA_DIR`` in .env → ``/research-data`` in the container).
"""

from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

from apps.market.models import Instrument
from apps.market.services import EstimateService, FilingService, FundamentalService, PriceService


class Command(BaseCommand):
    help = "Import prices / fundamentals / filings from the research corpus (read-only mount)"

    def add_arguments(self, parser):
        parser.add_argument(
            "--tickers", nargs="*", help="Subset of tickers (default: all with a raw dir)"
        )
        parser.add_argument("--no-prices", action="store_true")
        parser.add_argument("--no-fundamentals", action="store_true")
        parser.add_argument("--no-filings", action="store_true")
        parser.add_argument(
            "--no-html", action="store_true", help="Register filings without uploading HTML"
        )
        parser.add_argument(
            "--refresh-html",
            action="store_true",
            help="Re-store HTML of known filings when it differs",
        )
        parser.add_argument("--root", default=str(settings.RESEARCH_DATA_DIR))

    def handle(self, *args, **options):
        raw_root = Path(options["root"]) / "raw"
        if not raw_root.exists():
            raise CommandError(f"{raw_root} not found — set RESEARCH_DATA_DIR in .env and restart")

        tickers = (
            [t.upper() for t in options["tickers"]]
            if options["tickers"]
            else sorted(p.name for p in raw_root.iterdir() if p.is_dir())
        )
        prices, fundamentals, filings = PriceService(), FundamentalService(), FilingService()

        for ticker in tickers:
            instrument = Instrument.objects.filter(ticker=ticker).first()
            raw_dir = raw_root / ticker
            if instrument is None or not raw_dir.exists():
                self.stdout.write(
                    self.style.WARNING(f"{ticker}: skipped (no instrument or raw dir)")
                )
                continue
            parts = []
            if not options["no_prices"] and (raw_dir / "prices.csv").exists():
                parts.append(f"prices={prices.import_from_csv(instrument, raw_dir / 'prices.csv')}")
            if not options["no_fundamentals"]:
                parts.append(
                    f"fundamentals={fundamentals.import_from_research(instrument, raw_dir)}"
                )
                parts.append(
                    f"estimates={EstimateService().import_from_research(instrument, raw_dir)}"
                )
            if not options["no_filings"]:
                parts.append(
                    "filings="
                    + str(
                        filings.import_from_research(
                            instrument,
                            raw_dir,
                            with_html=not options["no_html"],
                            refresh_existing=options["refresh_html"],
                        )
                    )
                )
            self.stdout.write(f"{ticker}: " + ", ".join(parts))
        self.stdout.write(self.style.SUCCESS("done"))
