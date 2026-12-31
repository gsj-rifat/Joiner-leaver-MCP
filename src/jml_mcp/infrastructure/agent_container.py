# Copyright 2026 Golam Sarowar Jahan Rifat
# SPDX-License-Identifier: Apache-2.0

"""Wires the agent. It is a client of the server and gets none of its parts, writers or stores."""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path

import aiosqlite
from langgraph.checkpoint.serde.jsonplus import JsonPlusSerializer
from langgraph.checkpoint.sqlite.aio import AsyncSqliteSaver

from jml_mcp.agent.graph import build_graph
from jml_mcp.agent.nodes import Nodes
from jml_mcp.agent.reader import TicketReader
from jml_mcp.agent.run import TicketAgent
from jml_mcp.core.entities.config import RoleMatrix
from jml_mcp.core.interfaces.llm import LLMClient
from jml_mcp.core.interfaces.request_server import RequestServer
from jml_mcp.infrastructure.prompts import read_ticket_prompt


def checkpoint_serializer() -> JsonPlusSerializer:
    """Loads plain data only. By default a tampered checkpoint file could run code when read."""
    return JsonPlusSerializer(allowed_msgpack_modules=None)


@asynccontextmanager
async def open_agent(
    server: RequestServer, llm: LLMClient, checkpoints: Path, roles: RoleMatrix
) -> AsyncIterator[TicketAgent]:
    """Checkpoints get a file of their own, apart from the plans and the audit log. Of the roles
    only the names are used, for the prompt."""
    reader = TicketReader(llm, read_ticket_prompt(roles))
    async with aiosqlite.connect(checkpoints) as connection:
        saver = AsyncSqliteSaver(connection, serde=checkpoint_serializer())
        yield TicketAgent(build_graph(Nodes(server, reader), saver))
