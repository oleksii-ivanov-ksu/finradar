"""One-stage LLM pipeline: filing text + quantitative context -> investment view."""

from finradar_core.pipeline.calibration import calibrate_sigma, confidence_to_sigma
from finradar_core.pipeline.llm import (
    ChatClient,
    LLMTruncatedError,
    OpenAICompatibleClient,
    TransientLLMError,
)
from finradar_core.pipeline.singlestage import (
    ARCHITECTURE_ID,
    GenerationResult,
    QuantContext,
    SingleStageGenerator,
    SingleStageView,
)

__all__ = [
    "ARCHITECTURE_ID",
    "ChatClient",
    "GenerationResult",
    "LLMTruncatedError",
    "OpenAICompatibleClient",
    "QuantContext",
    "SingleStageGenerator",
    "SingleStageView",
    "TransientLLMError",
    "calibrate_sigma",
    "confidence_to_sigma",
]
