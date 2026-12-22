"""Blocks: the structured render list of an assistant message.

Pure functions over service output. ``data`` carries codes and numbers only (the frontend
resolves labels through i18n), except ``text`` which is the model's prose. The model can
never place a number into a block — only into its own text.
"""

from typing import Any

from apps.portfolios.models import Portfolio, ProposalVersion

BLOCK_TYPES = (
    "text",
    "citations",
    "proposal_summary",
    "weights_table",
    "metrics_compare",
    "position_list",
    "profile_card",
    "operation_receipt",
    "pending_action",
    "chart",
    "link",
    "notice",
    "quick_replies",
    "filing_quotes",
    "performance",
    "fundamentals",
    "valuation",
    "company_compare",
)
ALLOWED_ROUTES = frozenset(
    {
        "portfolio",
        "screener",
        "portfolios",
        "operations",
        "calendar",
        "company",
        "report",
        "risk-profile",
        "sofia",
        "news",
        "markets",
    }
)
SCREENS = {
    "portfolio.overview": {"name": "portfolio", "params": {"tab": "overview"}},
    "portfolio.positions": {"name": "portfolio", "params": {"tab": "analysis"}},
    "portfolio.analysis": {"name": "portfolio", "params": {"tab": "analysis"}},
    "portfolio.optimize": {"name": "portfolio", "params": {"tab": "optimize"}},
    "screener": {"name": "screener", "params": {}},
    "operations": {"name": "operations", "params": {}},
    "calendar": {"name": "calendar", "params": {}},
    "company": {"name": "company", "params": {}},
    "risk-profile": {"name": "risk-profile", "params": {}},
    "report": {"name": "report", "params": {}},
    "news": {"name": "news", "params": {}},
    "markets": {"name": "markets", "params": {}},
}
METRIC_ROWS = (
    ("expected_return_pct", "expected_return_{}_pct", "higher", 1, "pct"),
    ("volatility_pct", "volatility_{}_pct", "lower", 1, "pct"),
    ("return_per_risk", "return_per_risk_{}", "higher", 2, "ratio"),
)


def block(kind: str, data: dict[str, Any], source: str = "") -> dict[str, Any]:
    assert kind in BLOCK_TYPES, kind
    out: dict[str, Any] = {"type": kind, "data": data}
    if source:
        out["meta"] = {"source": source}
    return out


def text(markdown: str) -> dict[str, Any]:
    return block("text", {"markdown": markdown})


def notice(code: str, level: str = "info", params: dict[str, Any] | None = None, source: str = ""):
    return block("notice", {"level": level, "code": code, "params": params or {}}, source)


def link(screen: str, ticker: str | None = None, style: str = "button", label_key: str = ""):
    route = SCREENS.get(screen) or SCREENS["portfolio.overview"]
    params = dict(route["params"])
    if ticker and route["name"] == "company":
        params["ticker"] = ticker
    return block(
        "link",
        {
            "route": {"name": route["name"], "params": params, "query": {}},
            "label_key": label_key or f"sofia.links.{screen.replace('.', '_').replace('-', '_')}",
            "style": style,
        },
    )


def quick_replies(items: list[dict[str, Any]]):
    return block("quick_replies", {"items": items[:4]})


def chip(label_key: str, send_key: str, params: dict[str, Any] | None = None) -> dict[str, Any]:
    return {"label_key": label_key, "send_key": send_key, "params": params or {}}


def citations(items: list[dict[str, Any]]):
    return block("citations", {"chain": "weight<-view<-facts<-quotes", "items": items})


def position_list(
    variant: str,
    columns: list[str],
    rows: list[dict[str, Any]],
    truncated: int = 0,
    incomplete: list[str] | None = None,
    source: str = "",
):
    return block(
        "position_list",
        {
            "variant": variant,
            "columns": columns,
            "rows": rows,
            "truncated": truncated,
            "incomplete": {"missing": incomplete or []},
        },
        source,
    )


def proposal_summary(proposal: ProposalVersion, portfolio: Portfolio, source: str = ""):
    reasons = proposal.reasons or []
    metrics = proposal.metrics or {}
    params = proposal.params or {}
    counts = {
        action: sum(1 for r in reasons if r.get("action") == action)
        for action in ("buy", "sell", "hold")
    }
    return block(
        "proposal_summary",
        {
            "proposal_id": str(proposal.id),
            "status": proposal.status,
            "as_of": proposal.as_of.isoformat() if proposal.as_of else None,
            "is_active": portfolio.active_proposal_id == proposal.id,
            "tilt_strength": params.get("tilt_strength", metrics.get("tilt_strength")),
            "tilt_label": metrics.get("tilt_label"),
            "method": params.get("method"),
            "profile_version": getattr(proposal.profile_version, "version", None),
            "views_used": metrics.get("views_used"),
            "counts": counts,
            "turnover_pct": metrics.get("turnover_pct"),
            "buy_total": metrics.get("buy_total"),
            "sell_total": metrics.get("sell_total"),
            "cash_target_pct": metrics.get("cash_target_pct"),
            "constraints": proposal.constraints or {},
            "dropped": params.get("drop_tickers") or [],
            "added": params.get("extra_tickers") or [],
            "error": proposal.error or "",
        },
        source,
    )


def weights_table(proposal: ProposalVersion, source: str = ""):
    metrics = proposal.metrics or {}
    return block(
        "weights_table",
        {
            "proposal_id": str(proposal.id),
            "invested_value": metrics.get("invested_value"),
            "threshold_pp": 0.1,
            "rows": proposal.reasons or [],
            "unallocated_pct": metrics.get("cash_target_pct") or 0,
        },
        source,
    )


def metrics_compare(proposal: ProposalVersion, cap_pct: float | None = None, source: str = ""):
    metrics = proposal.metrics or {}
    rows = [
        {
            "key": key,
            "values": [metrics.get(tpl.format(col)) for col in ("current", "equal", "target")],
            "better": better,
            "digits": digits,
            "unit": unit,
        }
        for key, tpl, better, digits, unit in METRIC_ROWS
    ]
    notes: list[dict[str, Any]] = []
    capped = [
        r["ticker"]
        for r in proposal.reasons or []
        if cap_pct is not None and r.get("target") is not None and r["target"] >= cap_pct - 0.05
    ]
    if capped:
        notes.append({"code": "cap_binding", "params": {"tickers": capped, "cap_pct": cap_pct}})
    return block(
        "metrics_compare",
        {
            "variant": "proposal",
            "columns": ["current", "equal", "proposed"],
            "rows": rows,
            "active_share_vs_current_pct": metrics.get("active_share_vs_current_pct"),
            "turnover_pct": metrics.get("turnover_pct"),
            "cash_target_pct": metrics.get("cash_target_pct"),
            "cap_pct": cap_pct,
            "notes": notes,
            "basis_code": "model_estimate_not_forecast",
        },
        source,
    )


def profile_card(params: dict[str, Any], source: str = ""):
    return block("profile_card", params, source)


def operation_receipt(data: dict[str, Any], source: str = ""):
    return block("operation_receipt", data, source)


def chart(
    chart_type: str,
    series: list[dict[str, Any]],
    caption_code: str,
    caption_params: dict[str, Any] | None = None,
    y_unit: str = "bps",
    height: int = 200,
    source: str = "",
):
    assert chart_type in ("bar", "line", "area", "donut")
    return block(
        "chart",
        {
            "chart_type": chart_type,
            "height": height,
            "series": series,
            "options": {"y_unit": y_unit, "zero_line": True},
            "caption": {"code": caption_code, "params": caption_params or {}},
        },
        source,
    )


def filing_quotes(items: list[dict[str, Any]]):
    """Verified quotes of an answer about a report's text, numbered like its ``[n]`` marks."""
    return block("filing_quotes", {"items": items}, "search_filing")


def performance(data: dict[str, Any], source: str = ""):
    return block("performance", data, source)


def fundamentals(data: dict[str, Any], source: str = ""):
    return block("fundamentals", data, source)


def valuation(data: dict[str, Any], source: str = ""):
    return block("valuation", data, source)


def company_compare(data: dict[str, Any], source: str = ""):
    return block("company_compare", data, source)


def pending_action(action, title_key: str, params: list[dict[str, Any]], blockers=None):
    from apps.assistant.models import AssistantAction  # local: avoid import cycle at load

    return block(
        "pending_action",
        {
            "action_id": str(action.id),
            "tool": action.tool,
            "args_hash": action.args_hash,
            "title_key": title_key,
            "risk": action.risk,
            "status": action.status,
            "expires_at": action.expires_at.isoformat(),
            "params": params,
            "preview": action.preview.get("preview", {}),
            "blockers": blockers or [],
            "high_risk_ack": action.risk == "high"
            and action.status == AssistantAction.Status.PENDING,
        },
    )


def assign_ids(blocks: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Give every block a message-unique id (``b1``, ``b2``, …) for keys and aria wiring."""
    return [{**b, "id": f"b{i}"} for i, b in enumerate(blocks, start=1)]
