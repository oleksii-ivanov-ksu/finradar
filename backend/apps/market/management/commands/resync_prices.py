"""Re-fetch daily prices from a given day and put older bars on the provider's scale."""

from datetime import date

from django.core.management.base import BaseCommand, CommandError

from apps.market.models import Instrument
from apps.market.services import PriceService
from apps.market.tasks import get_fmp_client


class Command(BaseCommand):
    help = "Re-fetch prices from --start; repairs a jump left by a split (start before the jump)"

    def add_arguments(self, parser):
        parser.add_argument("--tickers", nargs="+", required=True)
        parser.add_argument("--start", required=True, type=date.fromisoformat)

    def handle(self, *args, **options):
        client = get_fmp_client()
        for ticker in options["tickers"]:
            instrument = Instrument.objects.filter(ticker=ticker.upper()).first()
            if instrument is None:
                raise CommandError(f"{ticker}: no such instrument")
            ok, error = PriceService().sync_from_fmp(instrument, client, start=options["start"])
            self.stdout.write(f"{instrument.ticker}: {'ok' if ok else error}")
