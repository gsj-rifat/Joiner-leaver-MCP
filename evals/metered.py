# Copyright 2026 Golam Sarowar Jahan Rifat
# SPDX-License-Identifier: Apache-2.0

"""A model client that stops before it spends more than it may."""

import time
from dataclasses import dataclass

from pydantic import BaseModel

from evals.pricing import estimate_cost
from jml_mcp.core.entities.usage import TokenUsage
from jml_mcp.core.interfaces.llm import LLMClient, LLMError

MAX_FAILURES = 3  # a wrong key or a used-up quota fails for every ticket, so do not go on


@dataclass
class Limit:
    """Shared by all tickets of a run. Calls that are already under way can pass it slightly."""

    max_usd: float
    failures: int = 0  # in a row


class MeteredClient(LLMClient):
    """One per ticket around one shared client, so it can tell what happened for that ticket."""

    def __init__(self, inner: LLMClient, model: str, limit: Limit) -> None:
        self._inner, self._model, self._limit = inner, model, limit
        self.answer: BaseModel | None = None
        self.error: str | None = None
        self.seconds: float | None = None
        self.refused = False  # not sent, because of the limit

    @property
    def usage(self) -> TokenUsage:
        return self._inner.usage

    def _may_send(self) -> bool:
        spent = estimate_cost(self._model, self._inner.usage)
        if spent is None or self._limit.failures >= MAX_FAILURES:
            return False
        return spent < self._limit.max_usd

    async def generate[T: BaseModel](self, system: str, user: str, schema: type[T]) -> T:
        if not self._may_send():
            self.refused = True
            raise LLMError("not sent, the limit of this run is reached")
        started = time.perf_counter()
        try:
            answer = await self._inner.generate(system, user, schema)
        except LLMError as error:
            self._limit.failures += 1
            self.error = str(error)
            raise
        finally:
            self.seconds = round(time.perf_counter() - started, 3)
        self._limit.failures = 0
        self.answer = answer
        return answer
