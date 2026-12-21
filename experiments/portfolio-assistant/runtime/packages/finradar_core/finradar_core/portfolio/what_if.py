"""Read-only "what if" recalculation of a saved allocation snapshot.

A change is applied to a copy of the frozen numerical inputs and the saved calculation is
repeated by :func:`replay_allocation`. Nothing is fetched or stored. Limits keep the meaning
they have in the product: caps and the cash minimum are shares of the whole portfolio.
"""

from dataclasses import dataclass, field

from finradar_core.pipeline.calibration import calibrate_sigma
from finradar_core.portfolio.replay import replay_allocation, seal_snapshot

CONFIDENCE_LEVELS = ("low", "medium", "high")
ADMITTED_CONFIDENCE = ("medium", "high")


@dataclass(frozen=True, slots=True)
class Changes:
    """Requested changes; ``None`` or an empty tuple leaves the saved input as it is."""

    max_asset_weight: float | None = None
    max_sector_weight: float | None = None
    min_cash: float | None = None
    tilt_strength: float | None = None
    confidence: tuple[tuple[str, str], ...] = ()
    remove_views: tuple[str, ...] = ()

    @property
    def empty(self) -> bool:
        return self == Changes()


@dataclass(frozen=True, slots=True)
class WhatIf:
    """Recalculated stages plus reasons why a requested view change had no effect."""

    result: dict
    notes: list[tuple[str, str]] = field(default_factory=list)  # (ticker, code)


def _check(value: float, lower: float, upper: float, name: str) -> float:
    if not lower <= value <= upper:  # also rejects NaN
        raise ValueError(f"{name} must be between {lower} and {upper}")
    return float(value)


def what_if(snapshot: dict, changes: Changes) -> WhatIf:
    """Recalculate ``snapshot`` with ``changes``; the snapshot itself is never modified."""
    replay_allocation(snapshot)  # schema, checksum and implementation must match first
    if changes.empty:
        raise ValueError("At least one change is required")
    changed = seal_snapshot(snapshot)  # detached copy
    changed.pop("outputs", None)
    inputs = changed["inputs"]
    constraints, settings = inputs["constraints"], inputs["settings"]
    if settings["method"] != "bl_view_tilt":
        raise ValueError("What-if is supported for the product method bl_view_tilt only")

    for name, value in (
        ("max_asset_weight", changes.max_asset_weight),
        ("max_sector_weight", changes.max_sector_weight),
        ("min_cash", changes.min_cash),
    ):
        if value is not None:
            constraints[name] = _check(value, 0.0, 1.0, name)
    if constraints["min_cash"] > constraints["max_cash"]:
        raise ValueError("Minimum cash exceeds maximum cash")
    if changes.tilt_strength is not None:
        settings["tilt_strength"] = _check(changes.tilt_strength, 0.0, 2.0, "tilt_strength")

    notes = _change_views(changed, changes)
    changed["sha256"] = seal_snapshot({k: v for k, v in changed.items() if k != "sha256"})["sha256"]
    return WhatIf(replay_allocation(changed), notes)


def _change_views(snapshot: dict, changes: Changes) -> list[tuple[str, str]]:
    inputs = snapshot["inputs"]
    context = snapshot.get("source_context", {})
    saved = context.get("views", {})
    admitted = {view["ticker"]: view for view in inputs["admitted_views"]}
    touched = [ticker for ticker, _ in changes.confidence] + list(changes.remove_views)
    if len(set(touched)) != len(touched):
        raise ValueError("Each company may be changed only once")
    unknown = [ticker for ticker in touched if ticker not in inputs["tickers"]]
    if unknown:
        raise ValueError(f"Not part of this calculation: {', '.join(unknown)}")

    notes: list[tuple[str, str]] = []
    for ticker in changes.remove_views:
        if admitted.pop(ticker, None) is None:
            notes.append((ticker, "signal_not_used"))
    for ticker, level in changes.confidence:
        if level not in CONFIDENCE_LEVELS:
            raise ValueError("Unknown confidence label")
        view = saved.get(ticker)
        if view is None:
            notes.append((ticker, "no_signal"))
        elif view["view_bps"] <= 0:
            notes.append((ticker, "signal_not_positive"))
        elif level not in ADMITTED_CONFIDENCE:
            admitted.pop(ticker, None)
        else:
            admitted[ticker] = {
                "ticker": ticker,
                "view_bps": view["view_bps"],
                "confidence": level,
                "sigma": calibrate_sigma(
                    level,
                    sigma_scale=context["profile_parameters"]["sigma_scale"],
                    analyst_dispersion=view["dispersion"],
                ),
            }
    inputs["admitted_views"] = [admitted[t] for t in inputs["tickers"] if t in admitted]
    return notes
