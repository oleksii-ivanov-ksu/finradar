"""Fail loudly when the configured assistant model cannot do tool calling on OpenRouter."""

import httpx
from django.conf import settings
from django.core.management.base import BaseCommand, CommandError


class Command(BaseCommand):
    help = "Verify that LLM_ASSISTANT_MODEL advertises `tools` in OpenRouter's model catalogue."

    def handle(self, *args, **options):
        url = f"{settings.OPENROUTER_BASE_URL.rstrip('/')}/models"
        try:
            response = httpx.get(url, params={"supported_parameters": "tools"}, timeout=20.0)
            response.raise_for_status()
        except httpx.HTTPError as exc:
            raise CommandError(
                f"Could not fetch the model catalogue: {type(exc).__name__}"
            ) from exc
        models = {m["id"]: m for m in response.json().get("data", [])}
        for name in ("LLM_ASSISTANT_MODEL", "LLM_ASSISTANT_FALLBACK_MODEL"):
            model_id = getattr(settings, name)
            entry = models.get(model_id)
            if entry is None:
                if name == "LLM_ASSISTANT_MODEL":
                    raise CommandError(f"{model_id} does not support tools (or is not routable).")
                self.stdout.write(self.style.WARNING(f"{name}={model_id}: no tool support"))
                continue
            pricing = entry.get("pricing", {})
            self.stdout.write(
                self.style.SUCCESS(
                    f"{name}={model_id}: tools ok, ctx {entry.get('context_length')}, "
                    f"${float(pricing.get('prompt', 0)) * 1e6:.3f}/M in, "
                    f"${float(pricing.get('completion', 0)) * 1e6:.3f}/M out"
                )
            )
