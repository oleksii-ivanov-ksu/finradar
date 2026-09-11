from finradar_core.pipeline.calibration import (
    calibrate_sigma,
    confidence_to_sigma,
    sigma_to_confidence,
)


def test_base_sigmas_and_fallback():
    assert confidence_to_sigma("high") == 0.01
    assert confidence_to_sigma("weird") == 0.03


def test_profile_scale_and_dispersion_adjustment():
    assert calibrate_sigma("medium", sigma_scale=1.5) == 0.045
    assert calibrate_sigma("high", analyst_dispersion=0.5) == 0.015
    assert calibrate_sigma("high", analyst_dispersion=0.1) == 0.01


def test_reverse_mapping():
    assert sigma_to_confidence(0.01) == "high"
    assert sigma_to_confidence(0.03) == "medium"
    assert sigma_to_confidence(0.08) == "low"
