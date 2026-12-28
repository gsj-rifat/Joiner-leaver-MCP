# Copyright 2026 Golam Sarowar Jahan Rifat
# SPDX-License-Identifier: Apache-2.0

"""Registers the tools that write questions and results on a ticket. It holds no logic either."""

from fastmcp import FastMCP
from mcp.types import ToolAnnotations

from jml_mcp.core.entities.note import PostedNote
from jml_mcp.core.entities.ticket import FormField
from jml_mcp.tools.approval import Approvals
from jml_mcp.tools.notes import post_questions, post_result
from jml_mcp.tools.plan import Planning
from jml_mcp.tools.step_call import Execution

_HINTS = ToolAnnotations(
    read_only_hint=False, destructive_hint=False, idempotent_hint=True, open_world_hint=False
)


def add_note_tools(
    mcp: FastMCP, planning: Planning, approvals: Approvals, execution: Execution
) -> None:
    @mcp.tool(name="post_questions", annotations=_HINTS)
    async def post_questions_tool(
        issue_key: str, contradicts: list[FormField], other_topic: bool
    ) -> PostedNote:
        """Ask the requester on the ticket. The server writes the text and adds its own questions.

        `contradicts` names the form fields that the ticket text contradicts, or is empty.
        `other_topic` means that nobody joins or leaves. Use it when a plan tool returns
        questions, the request type is blank, or the text does not fit the form. The same
        questions again post nothing.
        """
        return await post_questions(planning, approvals, issue_key, contradicts, other_topic)

    @mcp.tool(name="post_result", annotations=_HINTS)
    async def post_result_tool(plan_id: str) -> PostedNote:
        """Show on the ticket where a posted plan stands, step by step, from the server's record.

        Use it when the plan is finished, has to wait for a later day, or cannot go on. The same
        state again posts nothing.
        """
        return await post_result(approvals, execution, plan_id)
