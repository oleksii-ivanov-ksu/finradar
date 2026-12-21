"""Narrate the result of an executed action: one short, tool-free model call.

The action is already executed when this runs, so the narration must never be a single
point of failure: any error falls back to a deterministic sentence built from gettext
templates with the same numbers.
"""

import json
import logging
from typing import Any

from django.conf import settings
from django.utils.translation import get_language
from django.utils.translation import gettext as _

from apps.assistant.models import AssistantAction
from finradar_core.pipeline import ChatClient, OpenAICompatibleClient

logger = logging.getLogger(__name__)

INTERPRET_PROMPT = """You are Sofia, the assistant of the FinRadar demo robo-advisor. You are reporting \
the result of an action the person just confirmed in the interface. 2–3 plain sentences, no \
headings, no bold, no lists. Use ONLY the numbers in RESULT; never invent one. Name the binding \
constraint if there is one. Do not repeat the table — the interface shows it. State what \
changed and what did NOT change (accepting a proposal sets target weights only and creates \
no trades; a ledger record does not change target weights). Demo mode: no real trades. \
Ukrainian wording: «вплив звітності на частки», «дохідність на одиницю ризику», «запис \
операції», «цільові частки»."""


def _fmt_pct(value: Any) -> str:
    return "—" if value is None else f"{float(value):.1f} %"


class Interpreter:
    def __init__(self, client: ChatClient | None = None, model: str | None = None) -> None:
        self._client = client
        self.model = model or settings.LLM_ASSISTANT_MODEL

    def narrate(self, action: AssistantAction, result: dict[str, Any]) -> str:
        template = self.template(action, result)
        if not settings.OPENROUTER_API_KEY and self._client is None:
            return template
        client = self._client or OpenAICompatibleClient(
            api_key=settings.OPENROUTER_API_KEY, base_url=settings.OPENROUTER_BASE_URL, timeout=20.0
        )
        code = action.preview.get("language") or (get_language() or "en")[:2]
        lang = {
            "uk": "Відповідай українською мовою.",
            "ru": "Отвечай по-русски.",
        }.get(code, "Answer in English.")
        try:
            out = client.complete(
                model=self.model,
                system=f"{INTERPRET_PROMPT}\n{lang}",
                user=(
                    f"ACTION: {action.tool} {json.dumps(action.args, ensure_ascii=False)}\n"
                    f"RESULT: {json.dumps(result, ensure_ascii=False, default=str)[:4000]}"
                ),
                temperature=0.2,
                max_tokens=400,
                json_mode=False,
            )
        except Exception:  # noqa: BLE001 - narration is optional
            logger.exception("interpretation call failed; using template")
            return template
        text = (out.text or "").strip()
        return text or template

    @staticmethod
    def template(action: AssistantAction, result: dict[str, Any]) -> str:
        """Deterministic fallback sentence (gettext, English msgids)."""
        tool = action.tool
        if tool == "propose_close_position" and action.args.get("mode") == "sell_all":
            tool = "propose_add_operation"
        if tool == "propose_add_operation":
            return _(
                "Recorded a %(kind)s operation in the demo ledger. Cash is now %(cash)s. "
                "Target weights did not change; the latest proposal may now be stale."
            ) % {"kind": result.get("kind", ""), "cash": result.get("cash_after", "—")}
        if tool in ("propose_compute_proposal", "propose_close_position"):
            counts = result.get("counts") or {}
            metrics = result.get("metrics") or {}
            return _(
                "The proposal is computed: %(sell)s positions to sell, %(buy)s to buy, "
                "turnover %(turnover)s. Return per unit of risk: %(rpr)s. It is not accepted "
                "yet — this is a plan of target weights, not trades."
            ) % {
                "sell": counts.get("sell", 0),
                "buy": counts.get("buy", 0),
                "turnover": _fmt_pct(result.get("turnover_pct")),
                "rpr": (
                    "—"
                    if metrics.get("return_per_risk_target") is None
                    else f"{float(metrics['return_per_risk_target']):.2f}"
                ),
            }
        if tool == "propose_decision":
            action_word = result.get("action", "")
            if action_word in ("accept", "restore"):
                return _(
                    "The proposal is now the target for this portfolio. Only target weights "
                    "changed; no trades were created."
                )
            if action_word == "reject":
                return _("The proposal is rejected. You can restore it later.")
            return _("The decision is recorded.")
        return _("Done.")
