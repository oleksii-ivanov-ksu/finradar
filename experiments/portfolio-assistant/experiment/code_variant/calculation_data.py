"""The saved calculation as the file model-written code reads (variant B and its check)."""


def calculation_data(snapshot: dict) -> dict:
    """Numerical inputs, saved filing signals and saved results; no code, no evidence text."""
    context = snapshot["source_context"]
    return {
        **snapshot["inputs"],
        "views": {
            ticker: {key: view[key] for key in ("view_bps", "confidence", "dispersion")}
            for ticker, view in context["views"].items()
        },
        "sigma_scale": context["profile_parameters"]["sigma_scale"],
        "saved_result": snapshot["outputs"],
    }
