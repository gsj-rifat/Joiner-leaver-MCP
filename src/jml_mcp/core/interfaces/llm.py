# Copyright 2026 Golam Sarowar Jahan Rifat
# SPDX-License-Identifier: Apache-2.0

from abc import ABC, abstractmethod

from pydantic import BaseModel

from jml_mcp.core.entities.usage import TokenUsage


class LLMError(Exception):
    """A model call failed or its answer did not match the schema. Never carries the prompt."""


class LLMClient(ABC):
    """Provider-neutral way to get a validated, structured answer from an LLM.

    Implementations return an instance of `schema`, or raise `LLMError`. They must not log or
    put prompt text or secrets into the error.
    """

    @property
    @abstractmethod
    def usage(self) -> TokenUsage:
        """Tokens spent by this client so far, for cost reporting."""

    @abstractmethod
    async def generate[T: BaseModel](self, system: str, user: str, schema: type[T]) -> T:
        """Answer `user` under the `system` instruction, as a validated `schema` object."""
