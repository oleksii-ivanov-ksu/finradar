"""Shared access to the pilot's states, questions and Sofia's session (inside the backend)."""

import json
import os
from datetime import date
from pathlib import Path

import django

django.setup()

from apps.assistant.models import ChatSession  # noqa: E402
from apps.portfolios.models import Portfolio  # noqa: E402
from apps.portfolios.services import ProposalService  # noqa: E402

HERE = Path(__file__).parent
# "pilot" is for debugging; "main" is the set of the article, with its own database and results.
SUFFIX = "_main" if os.environ.get("QUESTION_SET") == "main" else ""


def load(name: str):
    return json.loads((HERE / f"{name}{SUFFIX}.json").read_text())


QUESTIONS = load("questions") if (HERE / f"questions{SUFFIX}.json").exists() else []
STATES = {s["id"]: s for s in load("states")["states"]} if (HERE / f"states{SUFFIX}.json").exists() else {}
GATEWAY_URL = "http://host.docker.internal:4000/v1"


def portfolio(state_id: str) -> Portfolio:
    return Portfolio.objects.get(name=STATES[state_id].get("portfolio_name", f"Pilot {state_id}"))


def session(state_id: str) -> ChatSession:
    owned = portfolio(state_id)
    return ChatSession.objects.create(
        user=owned.owner, portfolio=owned, as_of=date.fromisoformat(STATES[state_id]["as_of"])
    )


def snapshot(state_id: str) -> dict:
    proposal = ProposalService.for_portfolio(portfolio(state_id)).first()
    return proposal.params["allocation_snapshot"]
