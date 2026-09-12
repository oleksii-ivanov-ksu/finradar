"""Thin LLM boundary: an injectable chat-completion protocol plus lenient JSON parsing.

The generator depends on :class:`ChatClient`, not on a vendor SDK, so tests use a fake
and production wires the OpenAI-compatible client pointed at OpenRouter.
"""

import json
import re
from dataclasses import dataclass, field
from typing import Any, Protocol

import openai

ToolSpecDict = dict[str, Any]
"""OpenAI-style tool declaration: ``{"type": "function", "function": {name, description, parameters}}``."""
MessageDict = dict[str, Any]
"""One chat message: ``{"role": ..., "content": ...}`` plus ``tool_calls`` / ``tool_call_id``."""


class TransientLLMError(Exception):
    """Retryable: empty response or a transient API hiccup."""


class LLMTruncatedError(Exception):
    """Not retryable: the output hit ``max_tokens``; the same request would truncate again."""


@dataclass(frozen=True, slots=True)
class ChatUsage:
    input_tokens: int = 0
    output_tokens: int = 0


@dataclass(frozen=True, slots=True)
class ToolCall:
    """A function call requested by the model; ``arguments`` is the raw JSON string."""

    id: str
    name: str
    arguments: str

    def parsed_arguments(self) -> dict[str, Any]:
        """Decode ``arguments`` leniently; malformed JSON becomes an empty object."""
        if not self.arguments.strip():
            return {}
        try:
            value = parse_json_lenient(self.arguments)
        except json.JSONDecodeError:
            return {}
        return value if isinstance(value, dict) else {}


@dataclass(frozen=True, slots=True)
class ChatResult:
    text: str
    finish_reason: str | None
    usage: ChatUsage
    tool_calls: tuple[ToolCall, ...] = field(default_factory=tuple)


class ChatClient(Protocol):
    def complete(
        self,
        *,
        model: str,
        system: str,
        user: str,
        temperature: float,
        max_tokens: int,
        json_mode: bool,
    ) -> ChatResult: ...


class ToolChatClient(ChatClient, Protocol):
    """A chat client that can also run one step of an OpenAI-style tool-calling loop."""

    def complete_tools(
        self,
        *,
        model: str,
        messages: list[MessageDict],
        tools: list[ToolSpecDict],
        temperature: float,
        max_tokens: int,
        tool_choice: str = "auto",
    ) -> ChatResult: ...


def tool_result_message(tool_call_id: str, content: dict[str, Any]) -> MessageDict:
    """The message that feeds a tool result back to the model (compact JSON, never prose)."""
    return {
        "role": "tool",
        "tool_call_id": tool_call_id,
        "content": json.dumps(content, ensure_ascii=False, separators=(",", ":"), default=str),
    }


def assistant_tool_calls_message(result: ChatResult) -> MessageDict:
    """Re-encode the model's tool-call turn so it can be appended to ``messages``."""
    return {
        "role": "assistant",
        "content": result.text or None,
        "tool_calls": [
            {
                "id": call.id,
                "type": "function",
                "function": {"name": call.name, "arguments": call.arguments or "{}"},
            }
            for call in result.tool_calls
        ],
    }


class OpenAICompatibleClient:
    """``ChatClient`` over the OpenAI SDK; ``base_url`` selects OpenRouter."""

    def __init__(self, api_key: str, base_url: str | None = None, timeout: float = 120.0) -> None:
        self._client = openai.OpenAI(api_key=api_key, base_url=base_url, timeout=timeout)

    def complete(
        self,
        *,
        model: str,
        system: str,
        user: str,
        temperature: float,
        max_tokens: int,
        json_mode: bool,
    ) -> ChatResult:
        kwargs = {"response_format": {"type": "json_object"}} if json_mode else {}
        response = self._client.chat.completions.create(
            model=model,
            temperature=temperature,
            max_tokens=max_tokens,
            messages=[{"role": "system", "content": system}, {"role": "user", "content": user}],
            **kwargs,
        )
        return self._to_result(response)

    def complete_tools(
        self,
        *,
        model: str,
        messages: list[MessageDict],
        tools: list[ToolSpecDict],
        temperature: float,
        max_tokens: int,
        tool_choice: str = "auto",
    ) -> ChatResult:
        kwargs: dict[str, Any] = {}
        if tools:
            kwargs["tools"] = tools
            kwargs["tool_choice"] = tool_choice
        response = self._client.chat.completions.create(
            model=model,
            temperature=temperature,
            max_tokens=max_tokens,
            messages=messages,
            **kwargs,
        )
        return self._to_result(response)

    @staticmethod
    def _to_result(response: Any) -> ChatResult:
        if not response.choices:
            raise TransientLLMError("empty response")
        choice = response.choices[0]
        usage = ChatUsage(
            input_tokens=response.usage.prompt_tokens if response.usage else 0,
            output_tokens=response.usage.completion_tokens if response.usage else 0,
        )
        calls = tuple(
            ToolCall(
                id=call.id or f"call_{index}",
                name=call.function.name,
                arguments=call.function.arguments or "{}",
            )
            for index, call in enumerate(getattr(choice.message, "tool_calls", None) or [])
            if getattr(call, "function", None) is not None
        )
        return ChatResult(
            text=choice.message.content or "",
            finish_reason=getattr(choice, "finish_reason", None),
            usage=usage,
            tool_calls=calls,
        )


_FENCE_RE = re.compile(r"^```(?:json)?\s*(.*?)\s*```$", re.DOTALL | re.IGNORECASE)


def parse_json_lenient(text: str) -> dict:
    """Parse a JSON object that may be wrapped in markdown fences or surrounded by prose."""
    text = text.strip()
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        pass
    fence = _FENCE_RE.match(text)
    if fence:
        try:
            return json.loads(fence.group(1))
        except json.JSONDecodeError:
            pass
    start, end = text.find("{"), text.rfind("}")
    if start != -1 and end > start:
        return json.loads(text[start : end + 1])
    raise json.JSONDecodeError("No JSON object found in response", text, 0)
