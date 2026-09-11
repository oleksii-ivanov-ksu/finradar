"""Build the one-stage generator from settings (OpenRouter through the OpenAI SDK)."""

from django.conf import settings

from finradar_core.pipeline import OpenAICompatibleClient, SingleStageGenerator

METHOD_VERSION = "one_stage_v1"


def get_generator(model: str | None = None) -> SingleStageGenerator:
    client = OpenAICompatibleClient(
        api_key=settings.OPENROUTER_API_KEY, base_url=settings.OPENROUTER_BASE_URL
    )
    return SingleStageGenerator(client, model=model or settings.LLM_PIPELINE_MODEL)
