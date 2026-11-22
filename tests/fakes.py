"""Test doubles shared by several test packages."""

from collections.abc import Callable

from pydantic import BaseModel

from jml_mcp.core.interfaces.llm import LLMClient, LLMError


class FakeLLMClient(LLMClient):
    """Answers from a function, and records every call so tests can inspect the prompts."""

    def __init__(self, answer: Callable[[str, str], BaseModel | Exception]) -> None:
        self._answer = answer
        self.calls: list[tuple[str, str]] = []

    async def generate[T: BaseModel](self, system: str, user: str, schema: type[T]) -> T:
        self.calls.append((system, user))
        result = self._answer(system, user)
        if isinstance(result, Exception):
            raise result
        if not isinstance(result, schema):
            raise LLMError("fake answered with the wrong type")
        return result
