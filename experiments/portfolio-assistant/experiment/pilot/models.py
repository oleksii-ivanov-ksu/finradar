"""The four compared models, their routes, and the evaluator."""

import os

from django.conf import settings

from finradar_core.pipeline.llm import OpenAICompatibleClient

from common import GATEWAY_URL

MODELS = {
    "opus": ("gateway", "mysubs/claudecode/claude-opus-5-5"),
    "haiku": ("gateway", "mysubs/claudecode/claude-haiku-5-5"),
    "luna": ("openrouter", "openai/gpt-6-luna"),
    "gemini": ("openrouter", "google/gemini-3.8-flash"),
}
EVALUATOR = ("gateway", "mysubs/codex/gpt-6.2-sol")
MAX_TOKENS = 8000  # the product sends 700; raised equally for every model and variant


def client(route: str) -> OpenAICompatibleClient:
    if route == "gateway":
        return OpenAICompatibleClient(api_key=os.environ["GATEWAY_KEY"], base_url=GATEWAY_URL)
    return OpenAICompatibleClient(
        api_key=settings.OPENROUTER_API_KEY, base_url=settings.OPENROUTER_BASE_URL
    )
