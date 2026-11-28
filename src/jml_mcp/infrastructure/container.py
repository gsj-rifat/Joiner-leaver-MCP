"""The only place where concrete classes are chosen and wired together."""

from fastmcp import FastMCP

from jml_mcp.adapters.files.yaml_config import load_tickets
from jml_mcp.adapters.jira.in_memory import InMemoryTicketProvider
from jml_mcp.adapters.llm.gemini import GeminiClient
from jml_mcp.core.interfaces.llm import LLMClient
from jml_mcp.core.interfaces.tickets import TicketProvider
from jml_mcp.core.logic.settings_builder import ConfigError
from jml_mcp.infrastructure.config import Settings
from jml_mcp.server import build_server


def build_llm_client(settings: Settings) -> LLMClient:
    if settings.gemini_api_key is None or not settings.gemini_model:
        raise ConfigError("set GEMINI_API_KEY and GEMINI_MODEL in .env to use the LLM")
    return GeminiClient(
        model=settings.gemini_model,
        api_key=settings.gemini_api_key.get_secret_value(),
        timeout_seconds=settings.llm_timeout_seconds,
    )


def build_ticket_provider(settings: Settings) -> TicketProvider:
    return InMemoryTicketProvider(load_tickets(settings.config_dir / "demo_tickets.yaml"))


def build_app(settings: Settings) -> FastMCP:
    return build_server(build_ticket_provider(settings))
