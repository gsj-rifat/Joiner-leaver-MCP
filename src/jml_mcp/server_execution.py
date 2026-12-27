# Copyright 2026 Golam Sarowar Jahan Rifat
# SPDX-License-Identifier: Apache-2.0

"""Registers the tools that execute an approved plan. Like `server.py`, it holds no logic."""

from fastmcp import FastMCP
from mcp.types import ToolAnnotations

from jml_mcp.core.entities.execution import PlanHistory, StepRun
from jml_mcp.tools.execute import execute_step, get_audit
from jml_mcp.tools.step_call import Execution


def add_execution_tools(mcp: FastMCP, execution: Execution) -> None:
    @mcp.tool(
        name="execute_step",
        annotations=ToolAnnotations(
            read_only_hint=False,
            destructive_hint=True,
            idempotent_hint=True,
            open_world_hint=False,
        ),
    )
    async def execute_step_tool(plan_id: str, step_id: str) -> StepRun:
        """Run one step of an approved plan. The server checks the approval again for every step.

        Run the steps in the order of the plan. An error says why a step did not run: never work
        around it. After a failed step you may try it again, and you may run the steps that do not
        depend on it. `simulated` means dry run: nothing was changed, so never report it as done.
        If the account already exists, or a change could not be recorded, stop and tell a person.
        """
        return await execute_step(execution, plan_id, step_id)

    @mcp.tool(
        name="get_audit",
        annotations=ToolAnnotations(read_only_hint=True, open_world_hint=False),
    )
    async def get_audit_tool(plan_id: str) -> PlanHistory:
        """Show the status of every step of a plan, and every run or refusal in order.

        Use it to see what is left to do, and to report what really happened. A step can run once
        the steps in `depends_on` are done and `server_time` has reached `not_before`. `simulated`
        counts as done only while `mode` is `dry_run`. Run the steps that are ready before you
        wait for the others.
        """
        return await get_audit(execution, plan_id)
