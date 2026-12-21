"""Offline allocation replay from a versioned computational snapshot.

This replays saved views and covariance, not the LLM or the trade ledger. A checksum
detects accidental changes; it does not authenticate the snapshot or prove that an
explanation follows from the calculation. Historical snapshots remain separate.
"""

import hashlib
import json
from dataclasses import asdict
from importlib.metadata import version
from pathlib import Path

import numpy as np

from finradar_core.portfolio.black_litterman import (
    ViewData,
    black_litterman_posterior,
    build_view_matrices,
    compute_prior,
)
from finradar_core.portfolio.constraints import (
    PortfolioConstraints,
    check_constraints,
    invested_part_limit,
    round_targets_with_cash,
)
from finradar_core.portfolio.optimizer import apply_sector_caps, tilt_weights, view_tilt_weights

SNAPSHOT_VERSION = "allocation-replay-v1"


def implementation_fingerprint() -> dict[str, str]:
    """Record the numerical implementation and dependencies, without environment secrets."""
    directory = Path(__file__).parent
    files = ("black_litterman.py", "optimizer.py", "constraints.py", "replay.py", "covariance.py")
    result = {name: hashlib.sha256((directory / name).read_bytes()).hexdigest() for name in files}
    result.update({name: version(name) for name in ("numpy", "scipy", "scikit-learn")})
    return result


def snapshot_digest(snapshot: dict) -> str:
    """Hash canonical JSON excluding the checksum itself; reject nonfinite values."""
    payload = {key: value for key, value in snapshot.items() if key != "sha256"}
    return hashlib.sha256(
        json.dumps(payload, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()
    ).hexdigest()


def seal_snapshot(snapshot: dict) -> dict:
    """Detach data from caller-owned objects and add a checksum."""
    detached = json.loads(json.dumps(snapshot, allow_nan=False))
    detached["sha256"] = snapshot_digest(detached)
    return detached


def replay_allocation(snapshot: dict, *, verify_implementation: bool = True) -> dict:
    """Recompute allocation stages from frozen numerical inputs without ORM/network.

    Unsupported/modified snapshots fail explicitly. The default also rejects code
    or dependency drift. Diagnostic migration checks may opt out, but must report it.
    """
    if snapshot.get("schema_version") != SNAPSHOT_VERSION:
        raise ValueError("No supported allocation snapshot; legacy records require reconstruction")
    if snapshot.get("sha256") != snapshot_digest(snapshot):
        raise ValueError("Allocation snapshot checksum mismatch")
    if verify_implementation and snapshot.get("implementation") != implementation_fingerprint():
        raise ValueError("Allocation implementation differs from the saved snapshot")
    inputs = snapshot["inputs"]
    tickers = inputs["tickers"]
    cov = np.asarray(inputs["covariance"], dtype=float)
    if len(tickers) < 2 or len(set(tickers)) != len(tickers):
        raise ValueError("Expected at least two unique ordered tickers")
    if cov.shape != (len(tickers), len(tickers)) or not np.isfinite(cov).all():
        raise ValueError("Invalid covariance matrix")
    settings = inputs["settings"]
    method = settings["method"]
    if method not in ("bl_view_tilt", "bl_zscore_tilt"):
        raise ValueError("Unsupported allocation method")
    views = [ViewData(**entry) for entry in inputs["admitted_views"]]
    if any(v.ticker not in tickers or v.sigma <= 0 for v in views):
        raise ValueError("Invalid admitted view")
    if any(v.view_bps <= 0 or v.confidence not in ("medium", "high") for v in views):
        raise ValueError("Views must pass product sign/confidence admission before replay")
    if len({view.ticker for view in views}) != len(views):
        raise ValueError("Only one admitted view per ticker is supported")
    if set(inputs["zero_weight_tickers"]) & set(tickers):
        raise ValueError("Zero-weight tickers must be outside the numerical universe")
    constraints = PortfolioConstraints(**inputs["constraints"])
    equal = np.full(len(tickers), 1.0 / len(tickers))
    prior = compute_prior(cov, equal, delta=settings["delta"])
    p, q, omega = build_view_matrices(
        views,
        {ticker: index for index, ticker in enumerate(tickers)},
        len(tickers),
        prior=prior if settings["relative_views"] else None,
        periods_per_year=settings["periods_per_year"],
    )
    posterior = black_litterman_posterior(cov, prior, p, q, omega, tau=settings["tau"])
    # Limits are shares of total value; the stages below work on the invested part.
    max_weight = invested_part_limit(constraints.max_asset_weight, constraints.min_cash)
    max_sector = invested_part_limit(constraints.max_sector_weight, constraints.min_cash)
    tilt_options = {
        "tilt_strength": settings["tilt_strength"] if views else 0.0,
        "max_weight": max_weight,
        "min_weight": settings["min_weight"],
        "allow_cash": True,
    }
    if method == "bl_view_tilt":
        weights, multipliers = view_tilt_weights(
            posterior,
            prior,
            eligible=np.array([t in {v.ticker for v in views} for t in tickers]),
            dead_zone=settings["dead_zone"],
            **tilt_options,
        )
    else:
        weights = tilt_weights(posterior, **tilt_options)
        multipliers = None
    sector_weights = apply_sector_caps(
        weights,
        [inputs["sectors"].get(t, "unknown") for t in tickers],
        max_sector,
        max_weight,
    )
    raw = dict(zip(tickers, (sector_weights * (1 - constraints.min_cash)).tolist(), strict=True))
    rounded, cash = round_targets_with_cash(raw)
    rounded.update(dict.fromkeys(inputs["zero_weight_tickers"], 0.0))
    report = check_constraints(rounded, cash, constraints, inputs["sectors"])
    return {
        "prior": prior.tolist(),
        "posterior": posterior.tolist(),
        "multipliers": None if multipliers is None else multipliers.tolist(),
        "before_sector_caps": weights.tolist(),
        "after_sector_caps": sector_weights.tolist(),
        "raw_total_weights": raw,
        "target_weights_pct": {
            ticker: round(weight * 100, 2) for ticker, weight in rounded.items()
        },
        "cash_target_pct": round(cash * 100, 2),
        "constraints": {
            "feasible": report.feasible,
            "violations": [asdict(v) for v in report.violations],
        },
    }
