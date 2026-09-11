"""Thin LLM boundary: an injectable chat-completion protocol plus lenient JSON parsing.

The generator depends on :class:`ChatClient`, not on a vendor SDK, so tests use a fake
and production wires the OpenAI-compatible client pointed at OpenRouter.
"""

import json
import re
from dataclasses import dataclass
from typing import Protocol

import openai


class TransientLLMError(Exception):
    """Retryable: empty response or a transient API hiccup."""


class LLMTruncatedError(Exception):
    """Not retryable: the output hit ``max_tokens``; the same request would truncate again."""


@dataclass(frozen=True, slots=True)
class ChatUsage:
    input_tokens: int = 0
    output_tokens: int = 0


@dataclass(frozen=True, slots=True)
class ChatResult:
    text: str
    finish_reason: str | None
    usage: ChatUsage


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
        if not response.choices:
            raise TransientLLMError("empty response")
        choice = response.choices[0]
        usage = ChatUsage(
            input_tokens=response.usage.prompt_tokens if response.usage else 0,
            output_tokens=response.usage.completion_tokens if response.usage else 0,
        )
        return ChatResult(
            text=choice.message.content or "",
            finish_reason=getattr(choice, "finish_reason", None),
            usage=usage,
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
