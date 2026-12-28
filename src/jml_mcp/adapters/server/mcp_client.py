# Copyright 2026 Golam Sarowar Jahan Rifat
# SPDX-License-Identifier: Apache-2.0

import re
from typing import Any

from fastmcp import Client
from mcp.types import TextContent
from pydantic import BaseModel, ValidationError

from jml_mcp.core.entities.approval import ApprovalCheck, PostedPlan
from jml_mcp.core.entities.draft import PlanAnswer
from jml_mcp.core.entities.execution import PlanHistory
from jml_mcp.core.entities.note import PostedNote
from jml_mcp.core.entities.reading import TicketReading
from jml_mcp.core.entities.request import RequestType
from jml_mcp.core.entities.ticket import Ticket
from jml_mcp.core.interfaces.request_server import (
    RefusalCode,
    RequestServer,
    ServerDown,
    ServerRefusal,
)

_CODE = re.compile(r"([A-Z_]+): ")


def refusal_code(message: str) -> RefusalCode:
    """Only a code this client knows gets through, so no other word of a message does."""
    found = _CODE.match(message)
    known = found is not None and found[1] in RefusalCode.__members__
    return RefusalCode(found[1]) if found and known else RefusalCode.REFUSED


class McpRequestServer(RequestServer):
    """The tools of the server over MCP. The caller opens and closes the client."""

    def __init__(self, client: Client[Any]) -> None:
        self._client = client

    async def _call(self, name: str, **arguments: Any) -> dict[str, Any]:
        try:
            result = await self._client.call_tool(name, arguments, raise_on_error=False)
        except Exception:
            raise ServerDown("the server did not answer") from None
        if result.is_error:
            first = result.content[0] if result.content else None
            message = first.text if isinstance(first, TextContent) else ""
            raise ServerRefusal(refusal_code(message))
        return result.structured_content or {}

    async def _ask[T: BaseModel](self, schema: type[T], name: str, **arguments: Any) -> T:
        data = await self._call(name, **arguments)
        try:
            return schema.model_validate(data)
        except ValidationError:
            raise ServerDown("the answer of the server does not fit its contract") from None

    async def get_request(self, issue_key: str) -> Ticket:
        return await self._ask(Ticket, "get_request", issue_key=issue_key)

    async def plan(self, kind: RequestType, issue_key: str) -> PlanAnswer:
        return await self._ask(PlanAnswer, f"plan_{kind.value}", issue_key=issue_key)

    async def post_plan(self, plan_id: str) -> PostedPlan:
        return await self._ask(PostedPlan, "post_plan", plan_id=plan_id)

    async def post_questions(self, issue_key: str, reading: TicketReading) -> PostedNote:
        said = reading.model_dump(mode="json")
        return await self._ask(PostedNote, "post_questions", issue_key=issue_key, **said)

    async def check_approval(self, plan_id: str) -> ApprovalCheck:
        return await self._ask(ApprovalCheck, "check_approval", plan_id=plan_id)

    async def get_audit(self, plan_id: str) -> PlanHistory:
        return await self._ask(PlanHistory, "get_audit", plan_id=plan_id)

    async def execute_step(self, plan_id: str, step_id: str) -> None:
        await self._call("execute_step", plan_id=plan_id, step_id=step_id)

    async def post_result(self, plan_id: str) -> PostedNote:
        return await self._ask(PostedNote, "post_result", plan_id=plan_id)
