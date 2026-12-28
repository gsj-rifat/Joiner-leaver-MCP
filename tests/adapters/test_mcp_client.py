# Copyright 2026 Golam Sarowar Jahan Rifat
# SPDX-License-Identifier: Apache-2.0

"""The client hands on codes and validated answers, and no message of the server."""

from typing import Any

import pytest
from fastmcp import Client, FastMCP
from fastmcp.exceptions import ToolError

from jml_mcp.adapters.server.mcp_client import McpRequestServer, refusal_code
from jml_mcp.core.interfaces.request_server import RefusalCode, ServerDown, ServerRefusal


@pytest.mark.parametrize(
    ("message", "code"),
    [
        ("PLAN_SUPERSEDED: there is a newer plan", RefusalCode.PLAN_SUPERSEDED),
        ("FORM_CHANGED: plan again", RefusalCode.FORM_CHANGED),
        ("the step may not run. FORM_CHANGED: x", RefusalCode.REFUSED),
        ("LENA_NEU: is a name and no code", RefusalCode.REFUSED),
        ("ticket not found", RefusalCode.REFUSED),
        ("", RefusalCode.REFUSED),
    ],
)
def test_only_a_known_code_at_the_start_gets_through(message: str, code: RefusalCode) -> None:
    assert refusal_code(message) is code


def _server(answer: Any) -> FastMCP:
    mcp = FastMCP(name="fake")

    @mcp.tool
    async def post_plan(plan_id: str) -> dict[str, Any]:
        if isinstance(answer, Exception):
            raise answer
        return dict(answer)

    return mcp


async def test_an_error_of_a_tool_becomes_a_refusal_without_its_text() -> None:
    async with Client(_server(ToolError("FORM_CHANGED: Lena Neu"))) as client:
        with pytest.raises(ServerRefusal) as refusal:
            await McpRequestServer(client).post_plan("p")
    assert refusal.value.code is RefusalCode.FORM_CHANGED and "Lena" not in repr(refusal.value)


async def test_an_answer_outside_the_contract_is_no_answer() -> None:
    async with Client(_server({"plan_id": "p", "surprise": "Lena Neu"})) as client:
        with pytest.raises(ServerDown) as down:
            await McpRequestServer(client).post_plan("p")
    assert "Lena" not in repr(down.value)


async def test_a_client_without_a_connection_is_down_not_refused() -> None:
    client = Client(_server({}))
    with pytest.raises(ServerDown):
        await McpRequestServer(client).post_plan("p")
