"""Sofia side of variant B: a ``run_python`` tool added at run time by the experiment.

The product code is not changed: :func:`register` appends the tool to Sofia's registry in
the experiment process and switches the ready recalculation tool off.
"""

import json
import time
import uuid
from pathlib import Path

from django.conf import settings
from pydantic import Field

from apps.assistant import tools as registry
from apps.assistant.services import chat_service
from apps.assistant.tools.base import ToolArgs, ToolContext, ToolError, ToolKind, ToolResult, ToolSpec
from apps.portfolios.services import ProposalService
from calculation_data import calculation_data

RULES = Path(__file__).with_name("calculation_rules.md")
WAIT_SECONDS = 90
PROMPT = """
- For a "what if" question about the proposal, write Python and run it with run_python. The \
data is in /work/calculation.json; numpy is available, there is no network. Print what you \
need. Say which change you computed."""


class RunPythonArgs(ToolArgs):
    code: str = Field(max_length=12000, description="A complete Python program; print the results")


def _runner(exchange: Path):
    def run(ctx: ToolContext, args: RunPythonArgs) -> ToolResult:
        proposal = ProposalService.for_portfolio(ctx.require_portfolio()).first()
        snapshot = (proposal.params or {}).get("allocation_snapshot") if proposal else None
        if not snapshot:
            raise ToolError("no_saved_calculation", "There is no saved calculation.")
        job = uuid.uuid4().hex
        partial = exchange / f"{job}.new"
        partial.write_text(
            json.dumps({"code": args.code, "data": calculation_data(snapshot)}), encoding="utf-8"
        )
        partial.rename(exchange / f"{job}.request.json")
        answer = exchange / f"{job}.result.json"
        deadline = time.monotonic() + WAIT_SECONDS
        while not answer.exists():
            if time.monotonic() > deadline:
                raise ToolError("sandbox_unavailable", "The code could not be run.")
            time.sleep(0.2)
        return ToolResult(json.loads(answer.read_text(encoding="utf-8")))

    return run


def register(exchange: Path) -> None:
    """Variant B for this process: ``run_python`` instead of the recalculation tool."""
    spec = ToolSpec(
        "run_python",
        "Run a Python program next to the saved calculation data and return its output.",
        RunPythonArgs,
        ToolKind.READ,
        run=_runner(Path(exchange)),
    )
    registry.ALL_TOOLS = (*registry.ALL_TOOLS, spec)
    registry.REGISTRY[spec.name] = spec
    settings.LLM_ASSISTANT_WHAT_IF_ENABLED = False
    chat_service.TOOLS_PROMPT += f"{PROMPT}\n\n{RULES.read_text(encoding='utf-8')}"
