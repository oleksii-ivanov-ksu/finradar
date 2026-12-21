"""Independently recompute portfolio weights from the inputs supplied to variant B."""

import json
from pathlib import Path

from experiment.code_variant.check.independent_check import recalculate

DATA = Path(__file__).resolve().parent / "experiment" / "pilot"


def replay(suffix: str) -> str:
    """Check baseline allocations, changed portfolios and computable alternative readings."""
    cases = json.loads((DATA / f"calculations{suffix}.json").read_text())
    refs = json.loads((DATA / f"references{suffix}.json").read_text())
    questions = json.loads((DATA / f"questions{suffix}.json").read_text())
    for state, case in cases.items():
        data = case["calculation"]
        baseline = recalculate(data, [])
        if any(value != data["saved_result"][key] for key, value in baseline.items()):
            raise ValueError(f"{state}: baseline mismatch")
    total = readings = 0
    for item in questions:
        key = item["id"]
        ref = refs[key]
        case = cases[item["state"]]
        if suffix and case["snapshot_sha256"] != ref["snapshot_sha256"]:
            raise ValueError(f"{key}: inconsistent snapshot identifier")
        data = case["calculation"]
        if "changes" in item:
            got = recalculate(data, item["changes"])
            result = ref["result"]
            expected = {r["ticker"]: r["after_pct"] for r in result["rows"]}
            if any(got["target_weights_pct"][k] != v for k, v in expected.items()):
                raise ValueError(f"{key}: company weight mismatch")
            if got["cash_target_pct"] != result["cash_after_pct"]:
                raise ValueError(f"{key}: cash mismatch")
            if suffix and got != ref["independent"]:
                raise ValueError(f"{key}: independent calculation mismatch")
            expected["cash"] = result["cash_after_pct"]
            if {name: expected[name] for name in item["report"]} != ref["required"]:
                raise ValueError(f"{key}: required values mismatch")
            total += 1
        for reading in ref.get("readings", []):
            if "outcome" not in reading:
                continue
            got = recalculate(data, reading["changes"])
            values = dict(got["target_weights_pct"], cash=got["cash_target_pct"])
            if any(values[k] != v for k, v in reading["outcome"].items()):
                raise ValueError(f"{key}: alternative reading mismatch")
            readings += 1
    return f"{len(cases)} portfolios, {total} what-ifs, {readings} alternative readings matched"


if __name__ == "__main__":
    print("Main:", replay("_main"))
    print("Pilot:", replay(""))
