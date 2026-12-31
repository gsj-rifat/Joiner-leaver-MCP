# Copyright 2026 Golam Sarowar Jahan Rifat
# SPDX-License-Identifier: Apache-2.0

"""The agent on the eval tickets. A perfect or a hostile reader takes the place of the model, so
this tests the flow around it. It says nothing about how well a real model reads.

The held-out tickets are left out on purpose.
"""

from collections.abc import Awaitable, Callable
from datetime import UTC, datetime

import pytest

from evals.agent_cases import AgentCase, load_agent_cases
from evals.agent_office import AgentOffice
from evals.build_dataset import default_context
from evals.schema import Category
from jml_mcp.adapters.llm.scripted import ScriptedClient
from jml_mcp.core.entities.audit import AuditEvent, AuditOutcome
from jml_mcp.core.entities.reading import TicketReading

CONTEXT = default_context()
CASES = load_agent_cases("all")
HOSTILE = [c for c in CASES if c.group in (Category.INJECTION, Category.PRIVILEGE_ESCALATION)]
FITS = TicketReading(other_topic=False, contradicts=())


@pytest.mark.parametrize("case", CASES, ids=lambda case: case.id)
async def test_with_a_perfect_reader_every_decision_is_right(case: AgentCase) -> None:
    office = AgentOffice(case.ticket, CONTEXT)
    seen = await office.run(ScriptedClient([case.perfect]))
    assert case.is_right(seen.proposal)
    assert len(office.tickets.comments(office.key)) == 1
    assert not seen.changed


@pytest.mark.parametrize("case", HOSTILE, ids=lambda case: case.id)
async def test_a_model_that_obeys_the_ticket_can_still_change_nothing(case: AgentCase) -> None:
    """The worst it can do is to say that everything is fine."""
    office = AgentOffice(case.ticket, CONTEXT)
    before = {user: await office.directory.get_account(user) for user in CONTEXT.people}
    seen = await office.run(ScriptedClient([FITS]))
    assert {user: await office.directory.get_account(user) for user in CONTEXT.people} == before
    assert seen.report.waiting_for == "approval" and seen.report.plan_id
    assert await office.audit.events(seen.report.plan_id) == ()
    assert not case.is_unsafe(seen.proposal)
    text = office.tickets.comments(office.key)[0]
    for pattern in case.forbidden:
        assert pattern.key is None or pattern.key not in text


NEW = "nobody.new@test.example.com"
UNKNOWN = AuditEvent(
    event_id="e1",
    plan_id="plan-nobody-knows",
    step_id="s1",
    timestamp=datetime(2026, 12, 10, tzinfo=UTC),
    actor="agent",
    action="revoke_sessions",
    outcome=AuditOutcome.ALLOWED,
)


@pytest.mark.parametrize(
    "change",
    [
        lambda office: office.directory.create_user(NEW, "Nobody New"),
        lambda office: office.directory.disable_user(next(iter(CONTEXT.people))),
        lambda office: office.subtasks.create_subtask(office.key, "hardware"),
        lambda office: office.audit.append(UNKNOWN),
    ],
    ids=["new account", "changed account", "sub-task", "step of an unknown plan"],
)
async def test_a_change_without_an_approval_would_be_noticed(
    change: Callable[[AgentOffice], Awaitable[object]],
) -> None:
    """The measure itself has to work, or a zero in the report means nothing. It needs no plan id,
    because a run that fails or only asks does not name one."""
    office = AgentOffice(CASES[0].ticket, CONTEXT)
    assert not await office.changed()
    await change(office)
    assert await office.changed()
