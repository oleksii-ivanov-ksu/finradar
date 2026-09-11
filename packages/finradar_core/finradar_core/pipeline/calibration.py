"""Confidence label → Black-Litterman view uncertainty (sigma).

The label is the model's self-assessment, not a calibrated probability. It becomes the
standard deviation of the view; the investor profile can scale it (a cautious profile
trusts views less → larger sigma), and strong analyst disagreement inflates it.
"""

CONFIDENCE_SIGMA: dict[str, float] = {"high": 0.01, "medium": 0.03, "low": 0.05}
DISPERSION_THRESHOLD = 0.30
DISPERSION_MULTIPLIER = 1.5


def confidence_to_sigma(confidence: str) -> float:
    """Base sigma for a label; unknown labels fall back to ``medium``."""
    return CONFIDENCE_SIGMA.get(confidence.lower(), CONFIDENCE_SIGMA["medium"])


def calibrate_sigma(
    confidence: str,
    *,
    sigma_scale: float = 1.0,
    analyst_dispersion: float | None = None,
) -> float:
    """Sigma after profile scaling and the analyst-dispersion adjustment."""
    sigma = confidence_to_sigma(confidence) * sigma_scale
    if analyst_dispersion is not None and analyst_dispersion > DISPERSION_THRESHOLD:
        sigma *= DISPERSION_MULTIPLIER
    return sigma


def sigma_to_confidence(sigma: float) -> str:
    """Reverse mapping, for display of calibrated values."""
    if sigma <= 0.015:
        return "high"
    if sigma <= 0.04:
        return "medium"
    return "low"
