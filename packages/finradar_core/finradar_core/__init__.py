"""FinRadar analytics core.

Sub-packages:

- ``filings``   - SEC HTML parsing into sections, token chunking, quote grounding.
- ``pipeline``  - one-stage "filing + quant context -> view" LLM generator and
                  confidence -> sigma calibration.
- ``portfolio`` - covariance estimation, Black-Litterman posterior, weight tilting /
                  mean-variance optimisation, final-constraint checks.
- ``data``      - Financial Modeling Prep client (timeouts, retries, key-safe logging).

The package is framework-free: no Django imports, no database access. The backend
orchestrates it and persists results.
"""

__version__ = "0.1.0"
