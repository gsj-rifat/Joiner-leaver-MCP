"""The only place where concrete classes are chosen and wired together."""

from jml_mcp.adapters.llm.gemini import GeminiClient
from jml_mcp.core.interfaces.llm import LLMClient
from jml_mcp.core.logic.settings_builder import ConfigError
from jml_mcp.infrastructure.config import Settings


def build_llm_client(settings: Settings) -> LLMClient:
    if settings.gemini_api_key is None or not settings.gemini_model:
        raise ConfigError("set GEMINI_API_KEY and GEMINI_MODEL in .env to use the LLM")
    return GeminiClient(
        model=settings.gemini_model,
        api_key=settings.gemini_api_key.get_secret_value(),
        timeout_seconds=settings.llm_timeout_seconds,
    )
