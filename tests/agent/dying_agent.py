# Copyright 2026 Golam Sarowar Jahan Rifat
# SPDX-License-Identifier: Apache-2.0

"""An agent process that dies at one call, without a chance to clean up. Used by the crash tests.

Arguments: the URL of the server, the checkpoint file, "before" or "after", the name of the tool,
and the answer of the fake model as JSON.
"""

import asyncio
import os
import sys
from pathlib import Path
from typing import Any

from fastmcp import Client

from jml_mcp.adapters.server.mcp_client import McpRequestServer
from jml_mcp.core.entities.reading import TicketReading
from jml_mcp.infrastructure.agent_container import open_agent

from ..fakes import FakeLLMClient
from ..planning import MATRIX

DIED = 77


class DyingServer(McpRequestServer):
    async def _call(self, name: str, **arguments: Any) -> dict[str, Any]:
        _, _, _, when, tool, _ = sys.argv
        if (when, tool) == ("before", name):
            os._exit(DIED)
        result = await super()._call(name, **arguments)
        if (when, tool) == ("after", name):
            os._exit(DIED)
        return result


async def main() -> None:
    _, url, file, _, _, answer = sys.argv
    reading = TicketReading.model_validate_json(answer)
    model = FakeLLMClient(lambda *_: reading)
    async with (
        Client(url) as client,
        open_agent(DyingServer(client), model, Path(file), MATRIX) as agent,
    ):
        await agent.run("HR-1")


if __name__ == "__main__":
    asyncio.run(main())
