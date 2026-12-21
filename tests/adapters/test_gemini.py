# Copyright 2026 Golam Sarowar Jahan Rifat
# SPDX-License-Identifier: Apache-2.0

from typing import Any, cast

import pytest
from google import genai
from google.genai import errors

from jml_mcp.adapters.llm.gemini import GeminiClient
from jml_mcp.core.entities.proposal import Proposal, ProposalOutcome
from jml_mcp.core.interfaces.llm import LLMError

GOOD = '{"outcome": "clarify", "steps": [], "message": "Which Anna Schmidt?"}'


def meta(prompt: int | None, answer: int | None, thinking: int | None) -> Any:
    names = ("prompt_token_count", "candidates_token_count", "thoughts_token_count")
    return type("Meta", (), dict(zip(names, (prompt, answer, thinking), strict=True)))()


class FakeModels:
    def __init__(self, result: str | Exception | None, usage: Any = None) -> None:
        self.result = result
        self.usage = usage
        self.calls: list[dict[str, Any]] = []

    async def generate_content(self, **kwargs: Any) -> Any:
        self.calls.append(kwargs)
        if isinstance(self.result, Exception):
            raise self.result
        return type("Response", (), {"text": self.result, "usage_metadata": self.usage})()


def make_client(
    result: str | Exception | None, usage: Any = None
) -> tuple[GeminiClient, FakeModels]:
    models = FakeModels(result, usage)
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


async def test_tokens_are_counted_and_thinking_tokens_count_as_output() -> None:
    client, _ = make_client(GOOD, meta(prompt=1000, answer=200, thinking=300))
    await client.generate("sys", "user", Proposal)
    await client.generate("sys", "user", Proposal)
    usage = client.usage
    assert (usage.calls, usage.input_tokens, usage.output_tokens) == (2, 2000, 1000)


async def test_missing_usage_metadata_counts_the_call_but_no_tokens() -> None:
    client, _ = make_client(GOOD, meta(prompt=None, answer=None, thinking=None))
    await client.generate("sys", "user", Proposal)
    assert (client.usage.calls, client.usage.input_tokens, client.usage.output_tokens) == (1, 0, 0)
    no_meta_client, _ = make_client(GOOD, None)
    await no_meta_client.generate("sys", "user", Proposal)
    assert no_meta_client.usage.calls == 1


async def test_tokens_of_an_answer_that_fails_validation_are_still_counted() -> None:
    client, _ = make_client("not json", meta(prompt=10, answer=5, thinking=0))
    with pytest.raises(LLMError):
        await client.generate("sys", "user", Proposal)
    assert client.usage.input_tokens == 10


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
