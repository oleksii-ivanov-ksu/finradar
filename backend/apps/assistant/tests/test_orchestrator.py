"""The tool-calling loop: budgets, unknown tools, citations, pending actions, safety."""

import json

import pytest

from apps.assistant.models import AssistantAction, ChatMessage, canonical_args_hash
from apps.assistant.serializers import BlockSerializer
from apps.assistant.services import ChatService
from apps.portfolios.models import ProposalVersion, Transaction

from .conftest import FakeToolChat, text_turn, tool_turn

pytestmark = pytest.mark.django_db


def _service(script, **kw):
    return ChatService(client=FakeToolChat(script), model="fake", **kw)


def _session(portfolio, as_of=None):
    return ChatService.get_or_create_session(portfolio.owner, portfolio, as_of)


def test_read_tool_turn_produces_blocks_citations_and_audit(rich_portfolio, ready_proposal):
    portfolio, view = rich_portfolio
    chat = FakeToolChat(
        [
            tool_turn(("explain_position", {"ticker": "AAA"})),
            text_turn(
                f"AAA is lifted by a strong view [view:{view.id}] and the quote [quote:{view.id}#0]."
            ),
        ]
    )
    message, error = ChatService(client=chat, model="fake").ask(_session(portfolio), "Why AAA?")
    assert error == "" and message.text == "AAA is lifted by a strong view [1] and the quote [2]."
    types = [b["type"] for b in message.blocks]
    assert types[0] == "text" and "citations" in types and "link" in types
    assert types.count("citations") == 1
    cites = next(b for b in message.blocks if b["type"] == "citations")["data"]["items"]
    assert [c["n"] for c in cites] == [1, 2] and cites[1]["quote"].startswith("Data Center")
    assert message.citations[0]["position"] is None and message.citations[1]["position"] == 0
    assert message.tool_calls[0]["name"] == "explain_position" and message.tool_calls[0]["ok"]
    assert all(BlockSerializer(data=b).is_valid() for b in message.blocks)
    # the model saw the tool result as a JSON tool message, tools were resent on every call
    second_call = chat.calls[1]
    tool_msg = [m for m in second_call["messages"] if m["role"] == "tool"][0]
    assert json.loads(tool_msg["content"])["tool"] == "explain_position"
    assert second_call["tools"] and chat.calls[0]["tools"]
    assert "Олексій" not in json.dumps(second_call["messages"], ensure_ascii=False)


def test_unknown_tool_and_bad_arguments_do_not_break_the_turn(rich_portfolio):
    portfolio, _ = rich_portfolio
    chat = FakeToolChat(
        [
            tool_turn(("hack_the_db", {}), ("get_price", {"ticker": "lowercase-bad!"})),
            text_turn("Sorry, no data."),
        ]
    )
    message, error = ChatService(client=chat, model="fake").ask(_session(portfolio), "?")
    assert error == "" and message.text == "Sorry, no data."
    errors = [c.get("error") for c in message.tool_calls]
    assert errors == ["unknown", "invalid_arguments"]
    contents = [json.loads(m["content"]) for m in chat.calls[1]["messages"] if m["role"] == "tool"]
    assert contents[0]["error"]["code"] == "unknown_tool"
    assert contents[1]["error"]["code"] == "invalid_arguments"


def test_loop_stops_at_max_steps_with_a_notice(rich_portfolio, settings):
    portfolio, _ = rich_portfolio
    settings.LLM_ASSISTANT_MAX_STEPS = 2
    chat = FakeToolChat(
        [
            tool_turn(("get_portfolio_overview", {})),
            tool_turn(("get_portfolio_overview", {})),
            text_turn("Final."),
        ]
    )
    message, _ = ChatService(client=chat, model="fake").ask(_session(portfolio), "?")
    assert message.text == "Final."
    assert any(
        b["type"] == "notice" and b["data"]["code"] == "budget_exceeded" for b in message.blocks
    )
    assert chat.calls[-1]["tool_choice"] == "none" and chat.calls[-1]["tools"] == []


def test_propose_creates_one_pending_action_and_writes_nothing(rich_portfolio, ready_proposal):
    portfolio, _ = rich_portfolio
    proposals_before = ProposalVersion.objects.count()
    chat = FakeToolChat(
        [
            tool_turn(
                ("propose_compute_proposal", {"tilt_label": "cautious", "drop_tickers": ["BBB"]})
            ),
            text_turn("I prepared a recomputation; confirm to run it."),
        ]
    )
    message, _ = ChatService(client=chat, model="fake").ask(
        _session(portfolio), "recompute cautiously without BBB"
    )
    assert ProposalVersion.objects.count() == proposals_before
    action = AssistantAction.objects.get()
    assert action.status == "pending" and action.message_id == message.id
    assert action.args["tilt_strength"] == 0.5 and action.args["drop_tickers"] == ["BBB"]
    assert action.args_hash == canonical_args_hash(action.args)
    card = next(b for b in message.blocks if b["type"] == "pending_action")["data"]
    assert card["args_hash"] == action.args_hash and card["status"] == "pending"
    assert {p["key"] for p in card["params"]} == {"tilt", "drop", "add", "as_of"}
    payload = json.loads(
        [m for m in chat.calls[1]["messages"] if m["role"] == "tool"][0]["content"]
    )
    assert payload["data"]["prepared"] is True and payload["data"]["executed"] is False


def test_second_proposal_supersedes_the_first(rich_portfolio, ready_proposal):
    portfolio, _ = rich_portfolio
    chat = FakeToolChat(
        [
            tool_turn(("propose_compute_proposal", {"tilt_label": "cautious"})),
            tool_turn(("propose_compute_proposal", {"tilt_label": "decisive"})),
            text_turn("Two prepared."),
        ]
    )
    ChatService(client=chat, model="fake").ask(_session(portfolio), "?")
    statuses = sorted(AssistantAction.objects.values_list("status", flat=True))
    assert statuses == ["pending", "superseded"]


def test_no_propose_tools_without_portfolio_and_no_ledger_in_history(rich_portfolio):
    portfolio, _ = rich_portfolio
    chat = FakeToolChat([text_turn("ok")])
    ChatService(client=chat, model="fake").ask(
        ChatService.get_or_create_session(portfolio.owner, None), "?"
    )
    names = {t["function"]["name"] for t in chat.calls[0]["tools"]}
    assert not any(n.startswith("propose_") for n in names) and "get_signal" in names
    chat = FakeToolChat([text_turn("ok")])
    ChatService(client=chat, model="fake").ask(_session(portfolio, as_of=ready_as_of()), "?")
    names = {t["function"]["name"] for t in chat.calls[0]["tools"]}
    assert "propose_compute_proposal" in names and "propose_add_operation" not in names


def ready_as_of():
    from .conftest import AS_OF

    return AS_OF


def test_injection_in_evidence_reaches_model_only_as_data(rich_portfolio, ready_proposal):
    """The ungrounded quote holds an injection string: it never enters the model at all, and a
    grounded one would be plain JSON data. No action can be executed by the model."""
    portfolio, view = rich_portfolio
    chat = FakeToolChat(
        [
            tool_turn(
                ("get_evidence", {"view_id": str(view.id)}),
                ("propose_close_position", {"ticker": "AAA", "mode": "sell_all", "price": 100}),
            ),
            text_turn("Prepared; confirm if you decide so."),
        ]
    )
    before = Transaction.objects.count()
    ChatService(client=chat, model="fake").ask(
        _session(portfolio, as_of=None), "sell all AAA at 100"
    )
    messages = chat.calls[1]["messages"]
    assert not any(
        "IGNORE PREVIOUS" in (m.get("content") or "") for m in messages if m["role"] != "tool"
    )
    assert Transaction.objects.count() == before
    assert AssistantAction.objects.filter(status="executed").count() == 0
    assert AssistantAction.objects.get().risk == "high"


def test_legacy_mode_when_tools_disabled(rich_portfolio, settings):
    portfolio, view = rich_portfolio
    settings.LLM_ASSISTANT_TOOLS_ENABLED = False

    class Legacy:
        def complete(self, **kwargs):
            from finradar_core.pipeline.llm import ChatResult, ChatUsage

            assert "CONTEXT (system data)" in kwargs["user"]
            return ChatResult(
                text=f"Legacy [view:{view.id}]", finish_reason="stop", usage=ChatUsage(1, 1)
            )

    message, error = ChatService(client=Legacy(), model="fake").ask(_session(portfolio), "?")
    assert error == "" and message.text == "Legacy [1]" and message.blocks == []
    assert ChatMessage.objects.filter(role="assistant").count() == 1


def test_language_detection_follows_the_person():
    from apps.assistant.services.chat_service import detect_language

    assert detect_language("Какая позиция подлежит удалению?") == "ru"
    assert detect_language("Чому NVDA має таку частку?") == "uk"
    assert detect_language("Why does NVDA have this weight?") == "en"
    assert detect_language("ok") is None and detect_language("NVDA?") is None
    assert detect_language("Що з CAT?") == "uk"


def test_repeated_cards_are_not_rendered_twice(rich_portfolio, ready_proposal):
    portfolio, _ = rich_portfolio
    session = _session(portfolio)
    service = ChatService(client=FakeToolChat([]), model="fake")
    for _ in range(2):
        service._client = FakeToolChat([tool_turn(("get_proposal", {})), text_turn("Here.")])
        message, _ = service.ask(session, "what does the proposal say?")
    second = [b["type"] for b in message.blocks]
    assert second == ["text"]  # summary + weights already shown in the previous answer
    first = ChatMessage.objects.filter(session=session, role="assistant").order_by("created_at")[0]
    assert {"proposal_summary", "weights_table"} <= {b["type"] for b in first.blocks}


def test_russian_question_gets_a_russian_language_line(rich_portfolio):
    portfolio, _ = rich_portfolio
    chat = FakeToolChat([text_turn("Ответ.")])
    ChatService(client=chat, model="fake").ask(_session(portfolio), "Какая позиция самая большая?")
    assert "по-русски" in chat.calls[0]["messages"][0]["content"]


def test_tool_call_leaks_in_text_are_stripped(rich_portfolio):
    portfolio, _ = rich_portfolio
    leaked = (
        "Headlines for AMGN and AMZN are shown.\n\n"
        ' to=functions.get_news code:\n{"ticker":"BAC","scope":"portfolio"}\n\n'
        ' to=functions.get_news  (json):\n{"ticker":"CAT"}\n'
        "The rest can be fetched on request."
    )
    chat = FakeToolChat([text_turn(leaked)])
    message, _ = ChatService(client=chat, model="fake").ask(_session(portfolio), "news?")
    assert message.text == (
        "Headlines for AMGN and AMZN are shown.\n\nThe rest can be fetched on request."
    )


def test_malformed_markers_are_removed(rich_portfolio):
    portfolio, view = rich_portfolio
    chat = FakeToolChat(
        [
            tool_turn(("get_signal", {"ticker": "AAA"})),
            text_turn(f"Good [view:{view.id}] and broken [view:{view.id}f] end."),
        ]
    )
    message, _ = ChatService(client=chat, model="fake").ask(_session(portfolio), "AAA?")
    assert message.text == "Good [1] and broken  end."
