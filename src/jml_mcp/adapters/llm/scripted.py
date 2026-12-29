# Copyright 2026 Golam Sarowar Jahan Rifat
# SPDX-License-Identifier: Apache-2.0

from collections.abc import Iterable

from pydantic import BaseModel

from jml_mcp.core.entities.usage import TokenUsage
from jml_mcp.core.interfaces.llm import LLMClient, LLMError


class ScriptedClient(LLMClient):
    """A fake model that gives prepared answers in order. It reads nothing and costs nothing."""

    def __init__(self, answers: Iterable[BaseModel]) -> None:
        self._answers = iter(answers)

    @property
    def usage(self) -> TokenUsage:
        return TokenUsage()

    async def generate[T: BaseModel](self, system: str, user: str, schema: type[T]) -> T:
        answer = next(self._answers, None)
        if not isinstance(answer, schema):
            raise LLMError("the script has no fitting answer left")
        return answer
