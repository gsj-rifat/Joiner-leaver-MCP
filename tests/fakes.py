# Copyright 2026 Golam Sarowar Jahan Rifat
# SPDX-License-Identifier: Apache-2.0

"""Test doubles shared by several test packages."""

from collections.abc import Callable

from pydantic import BaseModel

from jml_mcp.core.entities.usage import TokenUsage
from jml_mcp.core.interfaces.llm import LLMClient, LLMError


class FakeLLMClient(LLMClient):
    """Answers from a function, and records every call so tests can inspect the prompts."""

    def __init__(
        self,
        answer: Callable[[str, str], BaseModel | Exception],
        tokens_per_call: tuple[int, int] = (0, 0),
    ) -> None:
        self._answer = answer
        self._tokens = tokens_per_call
        self._usage = TokenUsage()
        self.calls: list[tuple[str, str]] = []

    @property
    def usage(self) -> TokenUsage:
        return self._usage

    async def generate[T: BaseModel](self, system: str, user: str, schema: type[T]) -> T:
        self.calls.append((system, user))
        spent = TokenUsage(calls=1, input_tokens=self._tokens[0], output_tokens=self._tokens[1])
        self._usage = self._usage.plus(spent)
        result = self._answer(system, user)
        if isinstance(result, Exception):
            raise result
        if not isinstance(result, schema):
            raise LLMError("fake answered with the wrong type")
        return result
