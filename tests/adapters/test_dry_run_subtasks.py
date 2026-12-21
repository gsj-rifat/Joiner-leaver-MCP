# Copyright 2026 Golam Sarowar Jahan Rifat
# SPDX-License-Identifier: Apache-2.0

"""The dry-run writer for sub-tasks holds only a reader, so it has nothing to write with."""

import pytest

from jml_mcp.adapters.jira.in_memory import InMemoryTicketProvider
from jml_mcp.adapters.jira.subtasks import DryRunSubtasks, InMemorySubtasks
from jml_mcp.core.entities.directory import ChangeOutcome
from jml_mcp.core.interfaces.tickets import TicketNotFound

from ..contract.test_subtask_contract import ticket


def _real() -> InMemorySubtasks:
    return InMemorySubtasks(InMemoryTicketProvider([ticket("HR-1")]))


async def test_a_dry_run_creates_nothing() -> None:
    real = _real()
    for _ in range(2):
        result = await DryRunSubtasks(real).create_subtask("HR-1", "hardware")
        assert result.outcome is ChangeOutcome.SIMULATED
    assert await real.topics("HR-1") == frozenset()


async def test_a_dry_run_sees_a_sub_task_that_is_already_there() -> None:
    real = _real()
    await real.create_subtask("HR-1", "hardware")
    result = await DryRunSubtasks(real).create_subtask("HR-1", "hardware")
    assert result.outcome is ChangeOutcome.ALREADY_DONE


@pytest.mark.parametrize("key", ["HR-99", "HR-1/x"])
async def test_a_dry_run_refuses_what_the_ticket_system_would_refuse(key: str) -> None:
    with pytest.raises(TicketNotFound):
        await DryRunSubtasks(_real()).create_subtask(key, "hardware")
