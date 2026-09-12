"""Tool-calling transport helpers: parsing model tool calls and re-encoding messages."""

from types import SimpleNamespace

from finradar_core.pipeline.llm import (
    ChatResult,
    ChatUsage,
    OpenAICompatibleClient,
    ToolCall,
    assistant_tool_calls_message,
    tool_result_message,
)


def test_tool_call_parsed_arguments_is_lenient():
    assert ToolCall("c1", "get_price", '{"ticker": "AMGN"}').parsed_arguments() == {
        "ticker": "AMGN"
    }
    assert ToolCall("c1", "get_price", "").parsed_arguments() == {}
    assert ToolCall("c1", "get_price", "not json").parsed_arguments() == {}
    assert ToolCall("c1", "get_price", "[1, 2]").parsed_arguments() == {}


def test_response_conversion_extracts_tool_calls():
    response = SimpleNamespace(
        choices=[
            SimpleNamespace(
                finish_reason="tool_calls",
                message=SimpleNamespace(
                    content=None,
                    tool_calls=[
                        SimpleNamespace(
                            id="call_1",
                            function=SimpleNamespace(
                                name="get_proposal", arguments='{"which":"latest"}'
                            ),
                        )
                    ],
                ),
            )
        ],
        usage=SimpleNamespace(prompt_tokens=10, completion_tokens=3),
    )
    result = OpenAICompatibleClient._to_result(response)
    assert result.text == "" and result.finish_reason == "tool_calls"
    assert result.tool_calls == (ToolCall("call_1", "get_proposal", '{"which":"latest"}'),)
    assert result.usage == ChatUsage(10, 3)


def test_message_round_trip_encoders():
    result = ChatResult(
        text="",
        finish_reason="tool_calls",
        usage=ChatUsage(),
        tool_calls=(ToolCall("call_1", "get_price", '{"ticker":"AMGN"}'),),
    )
    assistant = assistant_tool_calls_message(result)
    assert assistant["role"] == "assistant" and assistant["content"] is None
    assert assistant["tool_calls"][0]["function"]["name"] == "get_price"
    tool = tool_result_message("call_1", {"tool": "get_price", "data": {"close": 300.5}})
    assert tool == {
        "role": "tool",
        "tool_call_id": "call_1",
        "content": '{"tool":"get_price","data":{"close":300.5}}',
    }
