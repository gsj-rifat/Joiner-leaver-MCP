# Copyright 2026 Golam Sarowar Jahan Rifat
# SPDX-License-Identifier: Apache-2.0

"""Behaviour every SubtaskProvider must show. Add a new implementation to SUBTASK_FACTORIES."""

import asyncio
from collections.abc import Callable
from datetime import UTC, datetime

import pytest

from jml_mcp.adapters.jira.in_memory import InMemoryTicketProvider
from jml_mcp.adapters.jira.subtasks import InMemorySubtasks
from jml_mcp.core.entities.directory import ChangeOutcome
from jml_mcp.core.entities.ticket import Ticket
from jml_mcp.core.interfaces.subtasks import SubtaskProvider
from jml_mcp.core.interfaces.tickets import TicketNotFound

SubtaskFactory = Callable[[list[Ticket]], SubtaskProvider]


def _in_memory(tickets: list[Ticket]) -> SubtaskProvider:
    return InMemorySubtasks(InMemoryTicketProvider(tickets))


SUBTASK_FACTORIES: list[SubtaskFactory] = [_in_memory]


def ticket(key: str) -> Ticket:
    return Ticket(
        issue_key=key,
        summary="s",
        description="d",
        status="Approved",
        reporter_id="acc-keller",
        created=datetime(2026, 12, 11, tzinfo=UTC),
    )


@pytest.fixture(params=SUBTASK_FACTORIES, ids=lambda factory: factory.__name__)
def subtasks(request: pytest.FixtureRequest) -> SubtaskProvider:
    factory: SubtaskFactory = request.param
    return factory([ticket("HR-1"), ticket("HR-2")])


async def test_a_sub_task_is_created_under_its_own_ticket_only(subtasks: SubtaskProvider) -> None:
    result = await subtasks.create_subtask("HR-1", "hardware")
    assert result.outcome is ChangeOutcome.APPLIED
    assert await subtasks.topics("HR-1") == {"hardware"}
    assert await subtasks.topics("HR-2") == frozenset()


async def test_a_ticket_gets_one_sub_task_per_topic(subtasks: SubtaskProvider) -> None:
    await subtasks.create_subtask("HR-1", "device_return")
    again = await subtasks.create_subtask("HR-1", "device_return")
    other = await subtasks.create_subtask("HR-1", "mailbox_handover")
    assert (again.outcome, other.outcome) == (ChangeOutcome.ALREADY_DONE, ChangeOutcome.APPLIED)
    assert await subtasks.topics("HR-1") == {"device_return", "mailbox_handover"}


async def test_many_calls_at_once_create_one_sub_task(subtasks: SubtaskProvider) -> None:
    calls = (subtasks.create_subtask("HR-1", "hardware") for _ in range(5))
    outcomes = [result.outcome for result in await asyncio.gather(*calls)]
    assert outcomes.count(ChangeOutcome.APPLIED) == 1


@pytest.mark.parametrize("key", ["HR-99", "hr-1", "HR-1/x", ""])
async def test_an_unknown_or_malformed_ticket_is_refused(
    subtasks: SubtaskProvider, key: str
) -> None:
    with pytest.raises(TicketNotFound):
        await subtasks.create_subtask(key, "hardware")
    with pytest.raises(TicketNotFound):
        await subtasks.topics(key)
