"""Confidence label -> Black-Litterman uncertainty (phase 1).

``confidence_to_sigma(label) -> float`` with the research defaults
high=0.01, medium=0.03, low=0.05, optionally scaled by the investor profile
(``sigma_scale``) and adjusted by analyst dispersion. Labels are the model's
self-assessment, not calibrated probabilities - never present "medium" as "70 %".
"""
