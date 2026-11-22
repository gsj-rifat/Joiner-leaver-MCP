from typing import Any, cast

import pytest
from google import genai
from google.genai import errors

from jml_mcp.adapters.llm.gemini import GeminiClient
from jml_mcp.core.entities.proposal import Proposal, ProposalOutcome
from jml_mcp.core.interfaces.llm import LLMError

GOOD = '{"outcome": "clarify", "steps": [], "message": "Which Anna Schmidt?"}'


class FakeModels:
    def __init__(self, result: str | Exception | None) -> None:
        self.result = result
        self.calls: list[dict[str, Any]] = []

    async def generate_content(self, **kwargs: Any) -> Any:
        self.calls.append(kwargs)
        if isinstance(self.result, Exception):
            raise self.result
        return type("Response", (), {"text": self.result})()


def make_client(result: str | Exception | None) -> tuple[GeminiClient, FakeModels]:
    models = FakeModels(result)
    sdk = type("Sdk", (), {"aio": type("Aio", (), {"models": models})()})()
    return GeminiClient(model="m-1", timeout_seconds=12, client=cast(genai.Client, sdk)), models


async def test_a_valid_answer_is_parsed_into_the_schema() -> None:
    client, _ = make_client(GOOD)
    proposal = await client.generate("be careful", "ticket text", Proposal)
    assert proposal.outcome is ProposalOutcome.CLARIFY
    assert proposal.message == "Which Anna Schmidt?"


async def test_the_request_asks_for_schema_constrained_json_at_temperature_zero() -> None:
    client, models = make_client(GOOD)
    await client.generate("be careful", "ticket text", Proposal)
    call = models.calls[0]
    config = call["config"]
    assert call["model"] == "m-1"
    assert call["contents"] == "ticket text"
    assert config.system_instruction == "be careful"
    assert config.response_mime_type == "application/json"
    assert config.response_json_schema == Proposal.model_json_schema()
    assert config.temperature == 0
    assert config.http_options.timeout == 12_000


async def test_an_api_error_becomes_an_llm_error_without_leaking_text() -> None:
    boom = errors.APIError(429, {"error": {"message": "echo of the secret prompt"}})
    client, _ = make_client(boom)
    with pytest.raises(LLMError) as raised:
        await client.generate("sys", "user", Proposal)
    assert "429" in str(raised.value)
    assert "secret prompt" not in str(raised.value)


@pytest.mark.parametrize("bad", ["not json", '{"outcome": "approve"}', "", None])
async def test_bad_answers_become_llm_errors(bad: str | None) -> None:
    client, _ = make_client(bad)
    with pytest.raises(LLMError) as raised:
        await client.generate("sys", "user", Proposal)
    assert "approve" not in str(raised.value)
