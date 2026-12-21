"""Build the pilot's portfolio states in a separate database from the research archives.

Prices and filing signals dated up to each state's date are imported into FinRadar and the
product computes a proposal. Nothing is taken from user data. Run with ``./in_backend.sh``.
"""

import csv
import json
import random
import sys
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from pathlib import Path

import django

django.setup()

from apps.analysis.services import CorpusViewImporter  # noqa: E402
from apps.market.models import Instrument  # noqa: E402
from apps.market.services import PriceService  # noqa: E402
from apps.portfolios.models import Portfolio  # noqa: E402
from apps.portfolios.services import PortfolioService, ProposalService, TransactionService  # noqa: E402
from apps.users.models import User  # noqa: E402
from apps.users.services import ProfileService  # noqa: E402
from apps.users.use_cases.create_demo_user import DEMO_ANSWERS  # noqa: E402

SEED = 20261213
DATA = Path("/research/data")
VIEWS = DATA / "v2" / "views_singlestage"
UNIVERSE = Path("/app/backend/config/data/universe_default.json")
OUT = Path(__file__).with_name("states.json")

# Limits are fractions; the profile is the demo profile with these three answers replaced.
SPECS = [
    {"id": "P1", "as_of": "2024-06-28", "n": 8, "cap": "0.20", "sector": "0.40", "cash": "0.05"},
    {"id": "P2", "as_of": "2023-06-30", "n": 10, "cap": "0.15", "sector": "0.30", "cash": "0.10"},
    {"id": "P3", "as_of": "2025-03-31", "n": 6, "cap": "0.25", "sector": "0.35", "cash": "0.05"},
    {"id": "P4", "as_of": "2024-12-31", "n": 12, "cap": "0.10", "sector": "0.35", "cash": "0"},
    {"id": "P5", "as_of": "2025-06-30", "n": 8, "cap": "0.15", "sector": "0.35", "cash": "0.20"},
]


def latest_view(ticker: str, as_of: str) -> dict | None:
    rows = [json.loads(p.read_text()) for p in (VIEWS / ticker).glob("view_*.json")]
    rows = [r for r in rows if r["view_date"] <= as_of]
    return max(rows, key=lambda r: r["view_date"]) if rows else None


def choose(spec: dict, pool: list[str], sectors: dict, used: set[str]) -> list[str]:
    """Seeded choice with at least three usable signals, fresh reports and three sectors."""
    rng = random.Random(f"{SEED}-{spec['id']}")
    as_of = date.fromisoformat(spec["as_of"])
    fresh = {}
    for ticker in pool:
        view = latest_view(ticker, spec["as_of"])
        if ticker not in used and view:
            if as_of - date.fromisoformat(view["view_date"]) <= timedelta(days=150):
                fresh[ticker] = view
    for _ in range(5000):
        basket = sorted(rng.sample(sorted(fresh), spec["n"]))
        usable = [
            t
            for t in basket
            if fresh[t]["view_bps"] > 0 and fresh[t]["confidence"] in {"medium", "high"}
        ]
        if len(usable) >= 3 and len({sectors[t] for t in basket}) >= 3:
            return basket
    raise RuntimeError(f"No basket for {spec['id']}")


def import_prices(instrument: Instrument, as_of: str) -> list[dict]:
    with (DATA / "raw" / instrument.ticker / "prices.csv").open(encoding="utf-8") as handle:
        rows = [r for r in csv.DictReader(handle) if "2019-01-01" <= r["date"][:10] <= as_of]
    PriceService().upsert_bars(instrument, rows, "research_corpus")
    return rows


def build(spec: dict, tickers: list[str], info: dict) -> dict:
    rng = random.Random(f"{SEED}-positions-{spec['id']}")
    as_of = date.fromisoformat(spec["as_of"])
    user = User.objects.create(email=f"{spec['id'].lower()}@experiment.local")
    answers = {
        **DEMO_ANSWERS,
        "max_position": spec["cap"],
        "max_sector": spec["sector"],
        "min_cash": spec["cash"],
    }
    profile = ProfileService().create_version(user, answers)
    portfolio = PortfolioService().create(
        user, name=spec.get("portfolio_name", f"Pilot {spec['id']}"), kind=Portfolio.Kind.DEMO, profile_version=profile
    )
    ledger = TransactionService()
    bought_on = datetime.combine(as_of - timedelta(days=45), datetime.min.time(), tzinfo=UTC)
    ledger.record(portfolio, kind="deposit", executed_at=bought_on, amount=Decimal("100000"))
    for ticker in tickers:
        instrument, _ = Instrument.objects.update_or_create(
            ticker=ticker,
            defaults={
                "name": info[ticker]["name"],
                "sector": info[ticker]["sector"],
                "industry": info[ticker].get("sub_industry", ""),
                "is_tracked": True,
            },
        )
        rows = import_prices(instrument, spec["as_of"])
        CorpusViewImporter(VIEWS).import_instrument(instrument, reground=False)
        instrument.views.filter(view_date__gt=as_of).delete()  # nothing from after the state
        price = next(
            Decimal(r["close"])
            for r in reversed(sorted(rows, key=lambda r: r["date"]))
            if r["date"][:10] <= bought_on.date().isoformat()
        )
        quantity = (Decimal(rng.randrange(6000, 14000)) * 8 / len(tickers) / price).to_integral()
        ledger.record(
            portfolio,
            kind="buy",
            executed_at=bought_on,
            instrument=instrument,
            quantity=max(quantity, Decimal(1)),
            price=price,
        )
    portfolio.refresh_from_db()
    service = ProposalService()
    proposal, error = service.create(portfolio, user, as_of=as_of)
    if error:
        raise RuntimeError(error)
    ok, error = service.compute(proposal)
    if not ok:
        raise RuntimeError(error)
    proposal.refresh_from_db()
    snapshot = proposal.params["allocation_snapshot"]
    views = snapshot["source_context"]["views"]
    admitted = {v["ticker"] for v in snapshot["inputs"]["admitted_views"]}
    return {
        **spec,
        "email": user.email,
        "companies": {
            t: {
                "name": info[t]["name"],
                "sector": info[t]["sector"],
                "weight_pct": proposal.target_weights.get(t, 0),
                "view_bps": views.get(t, {}).get("view_bps"),
                "confidence": views.get(t, {}).get("confidence"),
                "used": t in admitted,
            }
            for t in tickers
        },
        "cash_target_pct": proposal.metrics["cash_target_pct"],
    }


def main() -> None:
    if Portfolio.objects.filter(name__startswith="Pilot ").exists():
        sys.exit("The states already exist; drop the experiment database to rebuild.")
    import yaml

    pool = yaml.safe_load(Path("/research/universe.yaml").read_text())["universe"]["core"]
    info = {r["ticker"]: r for r in json.loads(UNIVERSE.read_text())["instruments"]}
    sectors = {t: info[t]["sector"] for t in pool}
    used: set[str] = set()
    states = []
    for spec in SPECS:
        tickers = choose(spec, pool, sectors, used)
        used |= set(tickers)
        state = build(spec, tickers, info)
        states.append(state)
        print(state["id"], state["as_of"], "cash", state["cash_target_pct"])
        for ticker, company in state["companies"].items():
            print(
                f"   {ticker:5s} {company['weight_pct']:6.2f}% {company['sector'][:14]:14s}"
                f" {company['view_bps']} {company['confidence']}{' *' if company['used'] else ''}"
                f"  {company['name'][:30]}"
            )
    OUT.write_text(json.dumps({"seed": SEED, "states": states}, indent=2) + "\n")


if __name__ == "__main__":
    main()
