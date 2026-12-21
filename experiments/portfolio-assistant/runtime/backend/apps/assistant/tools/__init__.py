"""Registry of Sofia's tools: name → :class:`ToolSpec`.

The catalogue offered to the model depends on the session (no propose tools without a
portfolio, no ledger tools in percent-only money scope or in historical mode).
"""

from collections.abc import Callable
from typing import Any

from django.conf import settings

from apps.assistant.tools.base import (
    Execution,
    MoneyScope,
    Preview,
    ToolArgs,
    ToolContext,
    ToolError,
    ToolKind,
    ToolResult,
    ToolSpec,
    sanitize_for_model,
)
from apps.assistant.tools.mutate import (
    CONTEXT_TOOLS,
    PROPOSE_TOOLS,
    finish_compute_proposal,
)
from apps.assistant.tools.read import READ_TOOLS

ALL_TOOLS: tuple[ToolSpec, ...] = (*READ_TOOLS, *CONTEXT_TOOLS, *PROPOSE_TOOLS)
REGISTRY: dict[str, ToolSpec] = {spec.name: spec for spec in ALL_TOOLS}
WHAT_IF_TOOL = "what_if_proposal"
# Tools whose execution is asynchronous: name → finisher run once the background job is done.
FINISHERS: dict[str, Callable[[ToolContext, dict[str, Any]], Execution]] = {
    "propose_compute_proposal": finish_compute_proposal,
    "propose_close_position": finish_compute_proposal,
}


def get(name: str) -> ToolSpec | None:
    return REGISTRY.get(name)


def available(ctx: ToolContext, tools_enabled: bool = True) -> list[ToolSpec]:
    """The tools the model may call in this turn."""
    if not tools_enabled:
        return []
    specs: list[ToolSpec] = []
    for spec in ALL_TOOLS:
        if spec.name == WHAT_IF_TOOL and not settings.LLM_ASSISTANT_WHAT_IF_ENABLED:
            continue
        if spec.kind == ToolKind.PROPOSE and ctx.portfolio is None:
            continue
        # Demo accounts are read-only: Sofia explains but never prepares an action for them.
        if spec.kind == ToolKind.PROPOSE and getattr(ctx.user, "is_demo", False):
            continue
        if spec.money_scope == MoneyScope.LEDGER and ctx.money_scope == "percent_only":
            continue
        if spec.money_scope == MoneyScope.LEDGER and spec.kind == ToolKind.PROPOSE and ctx.as_of:
            continue
        specs.append(spec)
    return specs


def schemas(specs: list[ToolSpec]) -> list[dict[str, Any]]:
    return [spec.schema() for spec in specs]


__all__ = [
    "ALL_TOOLS",
    "FINISHERS",
    "REGISTRY",
    "WHAT_IF_TOOL",
    "Execution",
    "MoneyScope",
    "Preview",
    "ToolArgs",
    "ToolContext",
    "ToolError",
    "ToolKind",
    "ToolResult",
    "ToolSpec",
    "available",
    "get",
    "sanitize_for_model",
    "schemas",
]
