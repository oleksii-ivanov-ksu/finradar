"""Building blocks of Sofia's tool catalogue.

A *tool* is a thin, typed wrapper over an existing service. Read tools execute inside the
model loop; ``propose_*`` tools never mutate — they validate, dry-run and return a preview
that becomes a pending action. Every result carries two payloads: ``for_model`` (compact,
rounded, ID-bearing, explicit field lists — never a serialised model instance) and
``blocks`` (what the interface renders). The model never needs to re-type a table.
"""

import re
import unicodedata
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import UTC, date, datetime, timedelta
from enum import StrEnum
from typing import Any

from pydantic import BaseModel, ConfigDict, ValidationError

from apps.assistant.models import ChatSession
from apps.portfolios.models import Portfolio

TICKER_PATTERN = r"^[A-Z.\-]{1,6}$"
_MARKER_RE = re.compile(r"\[(?:view|quote):[^\]]*\]|\[\[|\]\]|\{\{|\}\}|```")
_CONTROL_RE = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")


class ToolKind(StrEnum):
    READ = "read"
    PROPOSE = "propose"
    CONTEXT = "context"


class MoneyScope(StrEnum):
    """Which money fields a tool may expose to the model (see ARCHITECTURE §LLM boundary)."""

    NONE = "none"
    AGGREGATE = "aggregate"
    LEDGER = "ledger"


class ToolArgs(BaseModel):
    """Base for argument models: unknown keys are rejected, values are coerced."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class ToolError(Exception):
    """A business-level tool failure reported back to the model (never an HTTP error)."""

    def __init__(self, code: str, message: str, **details: Any) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.details = details

    def for_model(self) -> dict[str, Any]:
        return {"error": {"code": self.code, "message": self.message, **self.details}}


@dataclass(slots=True)
class ToolContext:
    """Everything a handler may know about the turn. Never the user's name or e-mail."""

    user: Any
    session: ChatSession
    portfolio: Portfolio | None
    as_of: date | None
    language: str = "en"
    memo: dict[str, Any] = field(default_factory=dict)
    views: dict[str, Any] = field(default_factory=dict)  # view id -> InvestmentView touched
    money_scope: str = "scoped"  # "scoped" | "percent_only"

    @property
    def as_of_dt(self) -> datetime:
        """Exclusive upper bound for point-in-time queries (``available_at < as_of_dt``)."""
        day = (self.as_of or date.today()) + timedelta(days=1)
        return datetime.combine(day, datetime.min.time(), tzinfo=UTC)

    @property
    def mode(self) -> str:
        return "historical" if self.as_of else "current"

    def require_portfolio(self) -> Portfolio:
        if self.portfolio is None:
            raise ToolError("no_portfolio", "No portfolio is selected in this conversation.")
        return self.portfolio


@dataclass(frozen=True, slots=True)
class ToolResult:
    for_model: dict[str, Any]
    blocks: list[dict[str, Any]] = field(default_factory=list)
    citations: list[dict[str, Any]] = field(default_factory=list)


@dataclass(frozen=True, slots=True)
class Preview:
    """Dry-run outcome of a ``propose_*`` tool: what the confirmation card shows."""

    title_key: str
    params: list[dict[str, Any]]
    preview: dict[str, Any]
    risk: str = "low"
    blockers: list[dict[str, Any]] = field(default_factory=list)
    for_model: dict[str, Any] = field(default_factory=dict)
    quick_replies: list[dict[str, Any]] = field(default_factory=list)
    extra_blocks: list[dict[str, Any]] = field(default_factory=list)


@dataclass(frozen=True, slots=True)
class Execution:
    """Outcome of executing a confirmed action."""

    status: str  # "executed" | "running" | "failed"
    result: dict[str, Any]
    blocks: list[dict[str, Any]] = field(default_factory=list)
    error: str = ""
    task_signature: Any = None  # Celery signature to run after commit (async actions)


ReadHandler = Callable[[ToolContext, Any], ToolResult]
PrepareHandler = Callable[[ToolContext, Any], Preview]
ExecuteHandler = Callable[[ToolContext, Any, dict[str, Any]], Execution]


@dataclass(frozen=True, slots=True)
class ToolSpec:
    name: str
    description: str
    args_model: type[ToolArgs]
    kind: ToolKind
    money_scope: MoneyScope = MoneyScope.NONE
    run: ReadHandler | None = None
    prepare: PrepareHandler | None = None
    execute: ExecuteHandler | None = None

    def validate(self, raw: dict[str, Any]) -> ToolArgs:
        try:
            return self.args_model.model_validate(raw)
        except ValidationError as exc:
            issues = "; ".join(
                f"{'.'.join(str(p) for p in e['loc']) or 'args'}: {e['msg']}"
                for e in exc.errors()[:4]
            )
            raise ToolError("invalid_arguments", f"Invalid arguments: {issues}") from exc

    def schema(self) -> dict[str, Any]:
        """OpenAI-style function declaration."""
        parameters = self.args_model.model_json_schema()
        parameters.pop("title", None)
        parameters["properties"] = {
            name: _simplify_property(prop)
            for name, prop in parameters.get("properties", {}).items()
        }
        parameters.setdefault("type", "object")
        parameters["additionalProperties"] = False
        return {
            "type": "function",
            "function": {
                "name": self.name,
                "description": self.description,
                "parameters": parameters,
            },
        }


def _simplify_property(prop: dict[str, Any]) -> dict[str, Any]:
    """Flatten ``anyOf [T, null]`` into ``T``: providers' function calling dislikes unions."""
    prop = dict(prop)
    prop.pop("title", None)
    options = prop.pop("anyOf", None)
    if options:
        real = [o for o in options if o.get("type") != "null"]
        if len(real) == 1:
            prop = {**real[0], **prop}
    if prop.get("default") is None:
        prop.pop("default", None)
    if prop.get("type") == "array" and isinstance(prop.get("items"), dict):
        prop["items"] = _simplify_property(prop["items"])
    return prop


def sanitize_for_model(text: str | None, limit: int = 400) -> str:
    """Free text from documents or people is data: strip controls, markers, fences."""
    if not text:
        return ""
    cleaned = unicodedata.normalize("NFKC", str(text))
    cleaned = _CONTROL_RE.sub("", cleaned)
    cleaned = _MARKER_RE.sub(" ", cleaned)
    cleaned = re.sub(r"\s+", " ", cleaned).strip()
    return cleaned[:limit]


def money(value: Any) -> float | None:
    """Round a money amount for the model; ``None`` stays ``None`` (0 ≠ missing)."""
    return None if value is None else round(float(value), 2)


def pct(value: Any, digits: int = 1) -> float | None:
    return None if value is None else round(float(value), digits)
