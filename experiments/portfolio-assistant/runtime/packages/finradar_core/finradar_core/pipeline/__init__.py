"""One-stage LLM pipeline: filing text + quantitative context -> investment view."""

from finradar_core.pipeline.calibration import calibrate_sigma, confidence_to_sigma
from finradar_core.pipeline.llm import (
    ChatClient,
    ChatResult,
    LLMTruncatedError,
    MessageDict,
    OpenAICompatibleClient,
    ToolCall,
    ToolChatClient,
    ToolSpecDict,
    TransientLLMError,
    assistant_tool_calls_message,
    tool_result_message,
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
    "ChatResult",
    "GenerationResult",
    "LLMTruncatedError",
    "MessageDict",
    "OpenAICompatibleClient",
    "QuantContext",
    "SingleStageGenerator",
    "SingleStageView",
    "ToolCall",
    "ToolChatClient",
    "ToolSpecDict",
    "TransientLLMError",
    "assistant_tool_calls_message",
    "calibrate_sigma",
    "confidence_to_sigma",
    "tool_result_message",
]
