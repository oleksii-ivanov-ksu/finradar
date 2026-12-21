"""Twelve portfolio states of the main set, in their own database. Rules as in the pilot.

Run with ``QUESTION_SET=main ./in_backend.sh python /exp/pilot/seed_main.py``. The companies of
the states do not overlap, because signals are imported per company up to the state's date.
"""

import json
import os
from pathlib import Path

import yaml
from seed_states import SEED, UNIVERSE, build, choose  # sets Django up

from apps.portfolios.models import Portfolio

OUT = Path(__file__).with_name("states_main.json")
# id, date, companies, company limit, sector limit, minimum cash (values the questionnaire allows)
SPECS = [
    ("M01", "2023-03-31", 8, "0.20", "0.40", "0.05"),
    ("M02", "2023-06-30", 10, "0.15", "0.35", "0.05"),
    ("M03", "2023-09-29", 6, "0.25", "0.50", "0"),
    ("M04", "2023-12-29", 11, "0.10", "0.30", "0.10"),
    ("M05", "2024-03-28", 8, "0.15", "0.30", "0.20"),
    ("M06", "2024-06-28", 9, "0.20", "0.35", "0.05"),
    ("M07", "2024-09-30", 7, "0.20", "0.40", "0.10"),
    ("M08", "2024-12-31", 9, "0.15", "0.35", "0"),
    ("M09", "2025-03-31", 6, "0.25", "0.40", "0.05"),
    ("M10", "2025-06-30", 7, "0.15", "0.35", "0.10"),
    ("M11", "2025-09-30", 6, "0.20", "0.50", "0.05"),
    ("M12", "2024-01-31", 7, "0.25", "0.35", "0.20"),
]


def main() -> None:
    assert os.environ["DB"] == "sofia_main", "run with QUESTION_SET=main"
    assert not Portfolio.objects.filter(name__startswith="Portfolio M").exists(), "already built"
    universe = yaml.safe_load(Path("/research/universe.yaml").read_text())["universe"]
    pool = [ticker for group in universe.values() for ticker in group]
    info = {r["ticker"]: r for r in json.loads(UNIVERSE.read_text())["instruments"]}
    sectors = {t: info[t]["sector"] for t in pool}
    used: set[str] = set()
    states = []
    for sid, as_of, n, cap, sector, cash in SPECS:
        spec = {
            "id": sid, "as_of": as_of, "n": n, "cap": cap, "sector": sector, "cash": cash,
            "portfolio_name": f"Portfolio {sid}",
        }
        tickers = choose(spec, pool, sectors, used)
        used |= set(tickers)
        state = build(spec, tickers, info)
        states.append(state)
        print(sid, as_of, "cash", state["cash_target_pct"], " ".join(tickers), flush=True)
    OUT.write_text(json.dumps({"seed": SEED, "states": states}, indent=2) + "\n")


if __name__ == "__main__":
    main()
