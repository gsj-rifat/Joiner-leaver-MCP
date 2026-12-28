# Copyright 2026 Golam Sarowar Jahan Rifat
# SPDX-License-Identifier: Apache-2.0

import json

from jml_mcp.agent.errors import AgentStop, StopCode
from jml_mcp.core.entities.reading import TicketReading
from jml_mcp.core.entities.ticket import Ticket
from jml_mcp.core.interfaces.llm import LLMClient


class TicketReader:
    """Lets the model compare the text of a ticket with its form, and checks the answer."""

    def __init__(self, llm: LLMClient, prompt: str) -> None:
        self._llm, self._prompt = llm, prompt

    async def read(self, ticket: Ticket) -> TicketReading:
        """The ticket goes in as JSON, so its text cannot pretend to be a part of the prompt."""
        shown = ticket.model_dump(mode="json", include={"summary", "description", "fields"})
        user = json.dumps(shown, ensure_ascii=False, indent=2)
        reading = await self._llm.generate(self._prompt, user, TicketReading)
        if any(getattr(ticket.fields, field.value) is None for field in reading.contradicts):
            raise AgentStop(StopCode.MODEL_ANSWER_INVALID)  # a blank field says nothing
        return reading
