"""Compare the implementation written from the rules alone with FinRadar's calculation.

Random portfolios, each recalculated unchanged and with "what if" changes. Run in the backend
image without network; see ``../README.md``.
"""

import random
import sys
from collections import Counter
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from calculation_data import calculation_data  # noqa: E402
from finradar_core.pipeline.calibration import calibrate_sigma  # noqa: E402
from finradar_core.portfolio.replay import (  # noqa: E402
    SNAPSHOT_VERSION,
    implementation_fingerprint,
    replay_allocation,
    seal_snapshot,
)
from finradar_core.portfolio.what_if import Changes, what_if  # noqa: E402
from independent_check import recalculate  # noqa: E402

PORTFOLIOS = 2000
SEED = 20261213
LEVELS = ("low", "medium", "high")


def make_snapshot(rng: random.Random) -> dict:
    n = rng.randint(3, 30)
    tickers = [f"T{i:02d}" for i in range(n)]
    gen = np.random.default_rng(rng.getrandbits(32))
    loadings = gen.normal(0, 0.12, (n, 4))
    cov = loadings @ loadings.T + np.diag(gen.uniform(0.01, 0.09, n))
    sigma_scale = rng.choice([0.75, 1.0, 1.5])
    views, admitted = {}, []
    for ticker in rng.sample(tickers, rng.randint(0, n)):
        view = {
            "view_bps": rng.choice([rng.randint(1, 300), rng.randint(-200, -1)]),
            "confidence": rng.choice(LEVELS),
            "dispersion": rng.choice([None, round(rng.uniform(0, 0.6), 3)]),
        }
        views[ticker] = view
        if view["view_bps"] > 0 and view["confidence"] != "low":
            admitted.append(
                {
                    "ticker": ticker,
                    "view_bps": view["view_bps"],
                    "confidence": view["confidence"],
                    "sigma": calibrate_sigma(
                        view["confidence"],
                        sigma_scale=sigma_scale,
                        analyst_dispersion=view["dispersion"],
                    ),
                }
            )
    sector_count = rng.randint(1, 5)
    data = {
        "schema_version": SNAPSHOT_VERSION,
        "implementation": implementation_fingerprint(),
        "inputs": {
            "tickers": tickers,
            "sectors": {t: f"s{rng.randrange(sector_count)}" for t in tickers},
            "covariance": cov.tolist(),
            "admitted_views": sorted(admitted, key=lambda v: tickers.index(v["ticker"])),
            "zero_weight_tickers": [f"Z{i}" for i in range(rng.choice([0, 0, 1, 2]))],
            "settings": {
                "method": "bl_view_tilt",
                "tilt_strength": rng.choice([0.0, 0.5, 1.0, 1.5, 2.0]),
                "delta": 2.5,
                "tau": 0.05,
                "relative_views": True,
                "periods_per_year": 4,
                "min_weight": rng.choice([0.0, 0.005]),
                "dead_zone": 0.05,
            },
            "constraints": {
                "max_asset_weight": rng.choice([0.05, 0.1, 0.15, 0.25, 0.5, 1.0]),
                "max_sector_weight": rng.choice([0.2, 0.3, 0.35, 0.5, 1.0]),
                "excluded_tickers": [],
                "excluded_sectors": [],
                "long_only": True,
                "min_cash": rng.choice([0.0, 0.05, 0.1, 0.3]),
                "max_cash": 1.0,
            },
        },
        "source_context": {"profile_parameters": {"sigma_scale": sigma_scale}, "views": views},
    }
    data["outputs"] = replay_allocation(seal_snapshot(data))
    return seal_snapshot(data)


def make_changes(rng: random.Random, tickers: list[str]) -> list[list[str]]:
    company = rng.choice(tickers)
    single = [
        f"max_position_pct={rng.choice([3, 5, 10, 15, 25, 40, 100])}",
        f"max_sector_pct={rng.choice([10, 20, 30, 40, 100])}",
        f"min_cash_pct={rng.choice([0, 10, 20, 30, 50, 100])}",
        f"filing_influence={rng.choice([0, 0.5, 1, 2])}",
        f"confidence:{company}={rng.choice(LEVELS)}",
        f"ignore_signal:{company}",
    ]
    return [[], *([c] for c in single), rng.sample(single[:4], 2), [single[2], single[5]]]


def reference(snapshot: dict, changes: list[str]) -> dict:
    if not changes:
        return replay_allocation(snapshot)
    fields: dict = {"confidence": (), "remove_views": ()}
    names = {
        "max_position_pct": "max_asset_weight",
        "max_sector_pct": "max_sector_weight",
        "min_cash_pct": "min_cash",
        "filing_influence": "tilt_strength",
    }
    for change in changes:
        if change.startswith("ignore_signal:"):
            fields["remove_views"] += (change.split(":")[1],)
        elif change.startswith("confidence:"):
            ticker, level = change.split(":")[1].split("=")
            fields["confidence"] += ((ticker, level),)
        else:
            name, value = change.split("=")
            scale = 1 if name == "filing_influence" else 100
            fields[names[name]] = float(value) / scale
    return what_if(snapshot, Changes(**fields)).result


def main() -> None:
    rng = random.Random(SEED)
    counts, kinds, worst = Counter(), Counter(), 0.0
    for _ in range(PORTFOLIOS):
        snapshot = make_snapshot(rng)
        data = calculation_data(snapshot)
        for changes in make_changes(rng, snapshot["inputs"]["tickers"]):
            ref = reference(snapshot, changes)
            own = recalculate(data, changes)
            assert own["target_weights_pct"].keys() == ref["target_weights_pct"].keys()
            diff = max(
                [abs(own["cash_target_pct"] - ref["cash_target_pct"])]
                + [
                    abs(own["target_weights_pct"][t] - w)
                    for t, w in ref["target_weights_pct"].items()
                ]
            )
            worst = max(worst, diff)
            label = "exact" if diff < 1e-9 else "within_0.011" if diff < 0.011 else "larger"
            counts[label] += 1
            if label != "exact":
                kind = "+".join(c.split("=")[0].split(":")[0] for c in changes) or "unchanged"
                kinds[f"{label} {kind}"] += 1
    print("portfolios", PORTFOLIOS, "cases", sum(counts.values()), "seed", SEED)
    print(dict(counts), "largest difference, points:", round(worst, 4))
    for name, number in kinds.most_common(12):
        print(f"  {number:6d}  {name}")
    if counts["larger"] or counts["within_0.011"]:  # the claim is exact agreement
        raise SystemExit(1)


if __name__ == "__main__":
    main()
