"""Run run_sofia with a longer wall-clock budget per answer (a sensitivity run, not the main one).

Everything else is the same code; only three product limits are raised: the wall-clock budget
(WALL_CLOCK_SECONDS), the number of model requests per answer and the number of tool executions.
"""

import os

import run_sofia
from apps.assistant.services import chat_service

from django.conf import settings

chat_service.WALL_CLOCK_BUDGET = float(os.environ["WALL_CLOCK_SECONDS"])
settings.LLM_ASSISTANT_MAX_STEPS = 10
chat_service.MAX_TOOL_EXECUTIONS = 12
print("limits per answer:", chat_service.WALL_CLOCK_BUDGET, "s, 10 requests, 12 tool executions", flush=True)
run_sofia.main()
