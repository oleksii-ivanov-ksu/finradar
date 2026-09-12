"""Prepared actions: confirm executes once, guards, async path, cancel, API contract."""

from datetime import timedelta
from decimal import Decimal

import pytest
from django.urls import reverse
from django.utils import timezone

from apps.assistant import tools as registry
from apps.assistant.models import AssistantAction, ChatMessage, canonical_args_hash
from apps.assistant.services import ActionService, ChatService
from apps.assistant.tools import ToolContext
from apps.assistant.tools.mutate import (
    AddOperationArgs,
    ComputeProposalArgs,
    DecisionArgs,
)
from apps.assistant.tools.read import READ_TOOLS  # noqa: F401 - registry import side effect
from apps.portfolios.models import Decision, ProposalVersion, Transaction

from .conftest import FakeToolChat, text_turn, tool_turn

pytestmark = pytest.mark.django_db


def _ctx(portfolio, as_of=None):
    session = ChatService.get_or_create_session(portfolio.owner, portfolio, as_of)
    return ToolContext(user=portfolio.owner, session=session, portfolio=portfolio, as_of=as_of)


def _prepare(ctx, name, args):
    spec = registry.get(name)
    return ActionService().prepare(ctx, spec, args, spec.prepare(ctx, args))


def test_confirm_deposit_executes_once_and_appends_receipt(rich_portfolio):
    portfolio, _ = rich_portfolio
    ctx = _ctx(portfolio)
    action = _prepare(ctx, "propose_add_operation", AddOperationArgs(kind="deposit", amount=1000))
    before = Transaction.objects.count()
    payload, code = ActionService().confirm(action, args_hash=action.args_hash)
    assert code == "" and payload["action"].status == "executed"
    assert Transaction.objects.count() == before + 1
    portfolio.refresh_from_db()
    assert portfolio.cash == Decimal("7000.00")
    message = payload["messages"][0]
    types = [b["type"] for b in message.blocks]
    assert types[0] == "text" and "operation_receipt" in types and "quick_replies" in types
    receipt = next(b for b in message.blocks if b["type"] == "operation_receipt")["data"]
    assert receipt["cash_after"] == 7000.0 and receipt["amount"] == 1000.0
    assert "Recorded a deposit" in message.text  # template narration (no API key in tests)
    # a second confirm of the same action does nothing
    again, code = ActionService().confirm(action, args_hash=action.args_hash)
    assert again is None and code == "action_executed" and Transaction.objects.count() == before + 1


def test_confirm_guards(rich_portfolio):
    portfolio, _ = rich_portfolio
    ctx = _ctx(portfolio)
    action = _prepare(ctx, "propose_add_operation", AddOperationArgs(kind="deposit", amount=10))
    assert ActionService().confirm(action, args_hash="deadbeef")[1] == "action_args_mismatch"
    high = _prepare(ctx, "propose_add_operation", AddOperationArgs(kind="withdrawal", amount=5000))
    assert high.risk == "high"
    assert ActionService().confirm(high, args_hash=high.args_hash)[1] == "action_ack_required"
    high.expires_at = timezone.now() - timedelta(minutes=1)
    high.save(update_fields=["expires_at"])
    assert ActionService().confirm(high, args_hash=high.args_hash, ack=True)[1] == "action_expired"
    action.refresh_from_db()
    assert action.status == "superseded"


def test_cancel_marks_action_and_block(rich_portfolio, ready_proposal):
    portfolio, _ = rich_portfolio
    chat = FakeToolChat(
        [tool_turn(("propose_decision", {"action": "accept"})), text_turn("Confirm?")]
    )
    message, _ = ChatService(client=chat, model="fake").ask(_ctx(portfolio).session, "accept it")
    action = AssistantAction.objects.get()
    ActionService().cancel(action)
    message.refresh_from_db()
    card = next(b for b in message.blocks if b["type"] == "pending_action")["data"]
    assert card["status"] == "cancelled" and action.status == "cancelled"
    assert Decision.objects.count() == 0


def test_confirm_accept_sets_target_and_creates_no_trades(rich_portfolio, ready_proposal):
    portfolio, _ = rich_portfolio
    ctx = _ctx(portfolio)
    action = _prepare(ctx, "propose_decision", DecisionArgs(action="accept"))
    before = Transaction.objects.count()
    payload, code = ActionService().confirm(action, args_hash=action.args_hash)
    assert code == "" and payload["action"].result["is_active"] is True
    portfolio.refresh_from_db()
    assert portfolio.active_proposal_id == ready_proposal.id
    assert Transaction.objects.count() == before
    assert "target" in payload["messages"][0].text


def test_confirm_compute_runs_async_and_finishes_with_summary(
    rich_portfolio, ready_proposal, django_capture_on_commit_callbacks
):
    portfolio, _ = rich_portfolio
    ctx = _ctx(portfolio)
    action = _prepare(
        ctx,
        "propose_compute_proposal",
        ComputeProposalArgs(tilt_label="cautious", drop_tickers=["BBB"]),
    )
    before = ProposalVersion.objects.count()
    with django_capture_on_commit_callbacks(execute=True):
        payload, code = ActionService().confirm(action, args_hash=action.args_hash)
        assert code == "" and payload["action"].status == "running" and payload["messages"] == []
    action.refresh_from_db()
    assert action.status == "executed" and ProposalVersion.objects.count() == before + 1
    new = ProposalVersion.objects.get(id=action.result["proposal_id"])
    assert (
        new.status == "ready"
        and new.params["tilt_strength"] == 0.5
        and new.params["drop_tickers"] == ["BBB"]
    )
    result = ChatMessage.objects.filter(session=ctx.session, role="assistant").latest("created_at")
    types = [b["type"] for b in result.blocks]
    assert types[0] == "text" and {
        "proposal_summary",
        "metrics_compare",
        "weights_table",
        "quick_replies",
    } <= set(types)
    summary = next(b for b in result.blocks if b["type"] == "proposal_summary")["data"]
    assert summary["dropped"] == ["BBB"] and summary["tilt_label"] == "cautious"
    assert "positions to sell" in result.text


def test_failed_execution_is_recorded_and_writes_nothing(rich_portfolio, monkeypatch):
    portfolio, _ = rich_portfolio
    ctx = _ctx(portfolio)
    action = _prepare(ctx, "propose_add_operation", AddOperationArgs(kind="deposit", amount=10))
    from apps.assistant.tools import mutate

    monkeypatch.setattr(mutate.TransactionService, "record", lambda self, *a, **k: (None, "nope"))
    payload, code = ActionService().confirm(action, args_hash=action.args_hash)
    assert code == "" and payload["action"].status == "failed" and payload["action"].error == "nope"
    assert payload["messages"][0].blocks[0]["data"]["code"] == "action_failed"


def test_action_api_confirm_cancel_and_ownership(api_client, rich_portfolio, ready_proposal):
    portfolio, _ = rich_portfolio
    api_client.force_authenticate(portfolio.owner)
    session = _ctx(portfolio).session
    chat = FakeToolChat(
        [
            tool_turn(("propose_add_operation", {"kind": "deposit", "amount": 250})),
            text_turn("Confirm?"),
        ]
    )
    ChatService(client=chat, model="fake").ask(session, "add a $250 deposit")
    action = AssistantAction.objects.get()
    listed = api_client.get(
        reverse("assistant:actions", args=[session.id]), {"status": "pending"}
    ).data
    assert [a["id"] for a in listed] == [str(action.id)]
    url = reverse("assistant:action-confirm", args=[session.id, action.id])
    bad = api_client.post(url, {"args_hash": "x" * 64}, format="json")
    assert bad.status_code == 409 and bad.data["code"] == "action_args_mismatch"
    ok = api_client.post(
        url, {"args_hash": action.args_hash}, format="json", HTTP_IDEMPOTENCY_KEY="k1"
    )
    assert ok.status_code == 200 and ok.data["action"]["status"] == "executed"
    assert ok.data["messages"][0]["blocks"][1]["type"] == "operation_receipt"
    replay = api_client.post(
        url, {"args_hash": action.args_hash}, format="json", HTTP_IDEMPOTENCY_KEY="k1"
    )
    assert replay.status_code == 200 and Transaction.objects.filter(kind="deposit").count() == 2
    detail = api_client.get(reverse("assistant:action-detail", args=[session.id, action.id])).data
    assert detail["status"] == "executed"
    after = api_client.get(
        reverse("assistant:messages", args=[session.id]), {"after": str(action.message_id)}
    ).data
    assert len(after) == 1 and after[0]["role"] == "assistant"
    # another user cannot see or confirm it
    from apps.portfolios.tests.factories import PortfolioFactory

    api_client.force_authenticate(PortfolioFactory().owner)
    assert api_client.post(url, {"args_hash": action.args_hash}, format="json").status_code == 404
    assert (
        api_client.post(
            reverse("assistant:action-cancel", args=[session.id, action.id])
        ).status_code
        == 404
    )


def test_session_patch_switches_context(api_client, rich_portfolio):
    portfolio, _ = rich_portfolio
    api_client.force_authenticate(portfolio.owner)
    session = _ctx(portfolio).session
    resp = api_client.patch(
        reverse("assistant:session-detail", args=[session.id]),
        {"as_of": "2024-06-30"},
        format="json",
    )
    assert resp.status_code == 200 and resp.data["as_of"] == "2024-06-30"
    session.refresh_from_db()
    assert str(session.as_of) == "2024-06-30"


def test_expired_actions_are_marked_when_messages_are_listed(api_client, rich_portfolio):
    portfolio, _ = rich_portfolio
    api_client.force_authenticate(portfolio.owner)
    ctx = _ctx(portfolio)
    action = _prepare(ctx, "propose_add_operation", AddOperationArgs(kind="deposit", amount=10))
    AssistantAction.objects.filter(id=action.id).update(
        expires_at=timezone.now() - timedelta(seconds=1)
    )
    api_client.get(reverse("assistant:messages", args=[ctx.session.id]))
    action.refresh_from_db()
    assert action.status == "expired"


def test_canonical_hash_is_order_independent():
    assert canonical_args_hash({"a": 1, "b": [1, 2]}) == canonical_args_hash({"b": [1, 2], "a": 1})


def test_session_list_is_paginated_with_total(api_client, rich_portfolio):
    portfolio, _ = rich_portfolio
    api_client.force_authenticate(portfolio.owner)
    for _ in range(8):
        ChatService.create_session(portfolio.owner, portfolio)
    first = api_client.get(reverse("assistant:session"), {"limit": 6, "offset": 0})
    assert len(first.data) == 6 and first["X-Total-Count"] == "8"
    second = api_client.get(reverse("assistant:session"), {"limit": 6, "offset": 6})
    assert len(second.data) == 2
    assert {s["id"] for s in first.data}.isdisjoint({s["id"] for s in second.data})
