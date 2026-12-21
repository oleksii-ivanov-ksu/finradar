"""Compute the correct answers before any model is asked and check them independently."""

import json
from pathlib import Path
import sys

from common import HERE, QUESTIONS, SUFFIX, session, snapshot  # sets Django up

sys.path.append(str(HERE.parent / "code_variant"))
sys.path.append(str(HERE.parent / "code_variant" / "check"))

from apps.assistant.services.context_builder import ContextBuilder  # noqa: E402
from apps.assistant.tools import ToolContext  # noqa: E402
from apps.assistant.tools.read import (  # noqa: E402
    ExplainPositionArgs,
    GetProfileArgs,
    GetProposalArgs,
    OverviewArgs,
    WhatIfArgs,
    explain_position,
    get_portfolio_overview,
    get_profile,
    get_proposal,
    what_if_proposal,
)
from calculation_data import calculation_data  # noqa: E402
from django.conf import settings  # noqa: E402
from independent_check import recalculate  # noqa: E402


def companies(ctx: ToolContext) -> list[dict]:
    """What Sofia can learn about each holding: name, sector, signal, quotes, proposal row."""
    tickers = sorted(p.instrument.ticker for p in ctx.portfolio.positions.all())
    return [explain_position(ctx, ExplainPositionArgs(ticker=t)).for_model for t in tickers]


def read(ctx: ToolContext, saved: dict, qid: str, reading: dict) -> dict:
    """One reading of an ambiguous question: its recalculation, checked independently."""
    if not reading.get("changes"):
        return {"meaning": reading["meaning"]}  # needs a new proposal, not a recalculation
    result = what_if_proposal(ctx, WhatIfArgs(changes=reading["changes"])).for_model
    own = recalculate(calculation_data(saved), reading["changes"])
    after = {row["ticker"]: row["after_pct"] for row in result["rows"]}
    assert own["cash_target_pct"] == result["cash_after_pct"], qid
    assert all(own["target_weights_pct"][t] == v for t, v in after.items()), qid
    assert any(row["change_pp"] for row in result["rows"]) or result["cash_change_pp"], f"{qid}: {reading} changes nothing"
    return {**reading, "outcome": {**after, "cash": result["cash_after_pct"]}}


def main() -> None:
    references = {}
    for item in QUESTIONS:
        chat = session(item["state"])
        ctx = ToolContext(
            user=chat.user,
            session=chat,
            portfolio=chat.portfolio,
            as_of=chat.as_of,
            money_scope=settings.ASSISTANT_MONEY_SCOPE,
        )
        saved = snapshot(item["state"])
        limits = saved["inputs"]["constraints"]
        reference = {
            "session": ContextBuilder().header(chat.portfolio, chat.user, chat.as_of),
            "current_proposal": get_proposal(ctx, GetProposalArgs()).for_model,
            "limits_pct": {
                key: round(limits[key] * 100, 2)
                for key in ("max_asset_weight", "max_sector_weight", "min_cash")
            },
        }
        reference["profile"] = get_profile(ctx, GetProfileArgs()).for_model
        reference["holdings"] = get_portfolio_overview(ctx, OverviewArgs()).for_model
        reference["companies"] = companies(ctx)
        universe = json.loads(Path("/app/backend/config/data/universe_default.json").read_text())
        tobacco = {r["ticker"] for r in universe["instruments"] if r.get("sub_industry") == "Tobacco"}
        if "tobacco" in reference["profile"].get("excluded_industries", []):
            weights = saved["outputs"]["target_weights_pct"]
            assert not any(weights.get(t) for t in tobacco), f"{item['state']}: excluded industry has a weight"
        if "changes" in item:
            result = what_if_proposal(ctx, WhatIfArgs(changes=item["changes"])).for_model
            own = recalculate(calculation_data(saved), item["changes"])
            after = {row["ticker"]: row["after_pct"] for row in result["rows"]}
            assert own["cash_target_pct"] == result["cash_after_pct"], item["id"]
            assert all(own["target_weights_pct"][t] == v for t, v in after.items()), item["id"]
            before = {row["ticker"]: row["before_pct"] for row in result["rows"]}
            after["cash"], before["cash"] = result["cash_after_pct"], result["cash_before_pct"]
            reference["result"] = result
            reference["independent"] = own
            reference["required"] = {name: after[name] for name in item["report"]}
            reference["before"] = {name: before[name] for name in item["report"]}
            print(
                item["id"],
                item["state"],
                " ".join(f"{n} {before[n]}->{after[n]}" for n in item["report"]),
                "|",
                "; ".join(n["reason"] for n in result["no_effect"]),
            )
        if "readings" in item:
            reference["readings"] = [read(ctx, saved, item["id"], r) for r in item["readings"]]
            outcomes = [json.dumps(r["outcome"] if "outcome" in r else r["meaning"], sort_keys=True) for r in reference["readings"]]
            assert len(set(outcomes)) == len(outcomes), f"{item['id']}: two readings give the same result"
        reference["snapshot_sha256"] = saved["sha256"]
        references[item["id"]] = reference
    (HERE / f"references{SUFFIX}.json").write_text(json.dumps(references, indent=2, default=str) + "\n")


if __name__ == "__main__":
    main()
