# Copyright 2026 Golam Sarowar Jahan Rifat
# SPDX-License-Identifier: Apache-2.0

"""The executor as the server wires it: DRY_RUN decides, and an approval on the ticket counts."""

from pathlib import Path

import pytest
from fastmcp import Client
from fastmcp.exceptions import ToolError

from jml_mcp.adapters.jira.in_memory import InMemoryTicketProvider
from jml_mcp.adapters.jira.subtasks import DryRunSubtasks, InMemorySubtasks
from jml_mcp.core.entities.plan import StepStatus
from jml_mcp.core.interfaces.directory import Directory
from jml_mcp.infrastructure.config import Settings
from jml_mcp.infrastructure.container import (
    build_app,
    build_approvals,
    build_directory,
    build_execution,
    build_planning,
    build_stores,
    build_ticket_provider,
)
from jml_mcp.tools.approval import post_plan
from jml_mcp.tools.execute import execute_step, get_audit
from jml_mcp.tools.plan import plan_joiner
from jml_mcp.tools.step_call import Execution

ROOT = Path(__file__).resolve().parents[2]
DIRS = {"config_dir": ROOT / "config", "runbook_dir": ROOT / "docs" / "runbooks"}
LENA = "lena.wagner@test.example.com"


def make(**fields: object) -> Settings:
    return Settings(_env_file=None, **(DIRS | fields))  # type: ignore[arg-type]


async def _approved_demo_plan(settings: Settings) -> tuple[Execution, Directory, str]:
    """HR-101 planned, posted, and approved by a person on the fake ticket system."""
    tickets, directory = build_ticket_provider(settings), build_directory(settings)
    plans, audit = build_stores(settings)
    planning = build_planning(settings, tickets, directory.reader, plans)
    draft = (await plan_joiner(planning, "HR-101")).plan
    assert draft is not None and isinstance(tickets, InMemoryTicketProvider)
    await post_plan(build_approvals(tickets, planning), draft.plan_id)
    tickets.set_status("HR-101", "Approved", "acc-vogel")
    return build_execution(settings, tickets, directory, planning, audit), directory, draft.plan_id


async def _run_all(execution: Execution, plan_id: str) -> set[StepStatus]:
    for step in (await get_audit(execution, plan_id)).steps:
        await execute_step(execution, plan_id, step.id)
    return {step.status for step in (await get_audit(execution, plan_id)).steps}


async def test_dry_run_is_the_default_and_writes_nothing(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("DRY_RUN", raising=False)
    execution, directory, plan_id = await _approved_demo_plan(make())
    assert isinstance(execution.subtasks, DryRunSubtasks)
    assert await _run_all(execution, plan_id) == {StepStatus.SIMULATED}
    assert await directory.reader.get_account(LENA) is None


async def test_without_dry_run_the_fake_directory_and_ticket_change() -> None:
    execution, directory, plan_id = await _approved_demo_plan(make(dry_run=False))
    assert await _run_all(execution, plan_id) == {StepStatus.DONE}
    account = await directory.reader.get_account(LENA)
    assert account is not None and account.enabled is False and account.licenses
    assert isinstance(execution.subtasks, InMemorySubtasks)
    assert await execution.subtasks.topics("HR-101") == {"hardware"}


async def test_the_wired_app_refuses_to_run_a_plan_that_nobody_approved() -> None:
    """Shows that all tools share one plan store, and that the refusal is in the audit log."""
    async with Client(build_app(make(dry_run=False))) as client:
        planned = await client.call_tool("plan_joiner", {"issue_key": "HR-101"})
        assert planned.structured_content is not None
        plan_id = planned.structured_content["plan"]["plan_id"]
        await client.call_tool("post_plan", {"plan_id": plan_id})
        with pytest.raises(ToolError, match="NOT_APPROVED"):
            await client.call_tool("execute_step", {"plan_id": plan_id, "step_id": "s1"})
        history = await client.call_tool("get_audit", {"plan_id": plan_id})
        person = await client.call_tool("check_user", {"upn": LENA})
    assert history.structured_content is not None and person.structured_content is not None
    assert [event["outcome"] for event in history.structured_content["events"]] == ["denied"]
    assert person.structured_content["exists"] is False
