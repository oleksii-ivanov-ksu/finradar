from django.urls import reverse

from apps.market.services import AnalystConsensusService
from apps.market.tests.factories import InstrumentFactory, PriceBarFactory
from apps.portfolios.tests.factories import PortfolioFactory


class FakeClient:
    def grades_consensus(self, symbol):
        return {
            "strongBuy": 2,
            "buy": 10,
            "hold": 3,
            "sell": 1,
            "strongSell": 0,
            "consensus": "Buy",
        }

    def price_target_consensus(self, symbol):
        return {"targetHigh": 150, "targetLow": 90, "targetConsensus": 120, "targetMedian": 118}

    def price_target_summary(self, symbol):
        return {
            "lastQuarterCount": 5,
            "lastQuarterAvgPriceTarget": 121,
            "lastYearCount": 20,
            "lastYearAvgPriceTarget": 110,
        }

    def grades(self, symbol, limit=20):
        return [
            {
                "date": "2026-09-01",
                "gradingCompany": "X",
                "previousGrade": "Hold",
                "newGrade": "Buy",
                "action": "Upgrade",
            }
        ]

    def grades_historical(self, symbol, limit=12):
        return [
            {"date": "2026-09-01", "analystRatingsBuy": 12, "analystRatingsHold": 3},
            {"date": "2026-08-01", "analystRatingsBuy": 11, "analystRatingsHold": 4},
        ]


def test_consensus_sync_and_endpoint(api_client, db):
    instrument = InstrumentFactory(ticker="ZZC", is_tracked=True)
    PriceBarFactory(instrument=instrument, close="100")
    ok, _ = AnalystConsensusService().sync_from_fmp(instrument, FakeClient())
    assert ok
    api_client.force_authenticate(PortfolioFactory().owner)
    data = api_client.get(reverse("market:instrument-consensus", args=["ZZC"])).data
    assert data["total"] == 16 and data["consensus"] == "Buy" and data["upside_pct"] == 20.0
    assert data["recent_grades"][0]["action"] == "upgrade"
    assert [r["date"] for r in data["rating_history"]] == ["2026-08-01", "2026-09-01"]
    assert api_client.get(reverse("market:instrument-consensus", args=["NOPE"])).status_code == 404
