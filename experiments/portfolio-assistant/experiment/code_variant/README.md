# Variant B: model-written code

Experiment only; nothing here is part of the product.

| File | Purpose |
|---|---|
| `calculation_rules.md` | Description of the calculation the model gets instead of the code |
| `calculation_data.py` | The saved calculation as `calculation.json` |
| `sandbox.py` | Runs the model's code in a throwaway container: no network, read-only, 30 s, 512 MB |
| `broker.py` | Host process that runs jobs from a shared folder, so Sofia's container needs no Docker access |
| `code_tool.py` | Adds the `run_python` tool to Sofia at run time and switches `what_if_proposal` off |
| `check/independent_check.py` | Implementation written from `calculation_rules.md` alone by a separate AI agent |
| `check/compare.py` | Compares it with FinRadar's calculation on random portfolios |

Run the comparison (from any folder; `$FINRADAR` and `$HERE` are absolute paths):

    docker run --rm --network none -v "$FINRADAR/packages:/app/packages:ro" -v "$HERE:/exp:ro" \
        finradar-backend:latest python -B /exp/check/compare.py

Result on 2026-12-13 (seed 20261213): 2000 random portfolios, 18000 cases, all weights and cash identical.

The sandbox hides FinRadar's source with an empty `/app`; no other copy was found in the image.
