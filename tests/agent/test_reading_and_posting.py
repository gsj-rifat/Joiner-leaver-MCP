# Copyright 2026 Golam Sarowar Jahan Rifat
# SPDX-License-Identifier: Apache-2.0

"""From the ticket to a posted plan, or to questions. The model can only stop a plan."""

from pathlib import Path

import pytest
from fastmcp import Client

from jml_mcp.adapters.server.mcp_client import McpRequestServer
from jml_mcp.agent.errors import AgentStop
from jml_mcp.agent.run import Outcome
from jml_mcp.core.entities.reading import TicketReading
from jml_mcp.core.entities.ticket import FormField, TicketFields
from jml_mcp.core.interfaces.llm import LLMError
from jml_mcp.infrastructure.agent_container import open_agent

from ..execution_desk import LEAVER, TICKET_TEXT
from ..planning import MATRIX
from .agent_desk import FITS, OTHER_TOPIC, AgentDesk

ROLE = TicketReading(other_topic=False, contradicts=(FormField.ROLE,))


@pytest.mark.parametrize("dry_run", [True, False])
async def test_a_plan_that_fits_is_posted_and_waits_for_a_person(
    tmp_path: Path, dry_run: bool
) -> None:
    desk = AgentDesk(tmp_path, dry_run=dry_run)
    report = await desk.agent_run()
    assert (report.outcome, report.waiting_for) == (Outcome.WAITING, "approval")
    assert len(desk.comments) == 1 and "Plan for this joiner request" in desk.comments[0]
    assert "execute_step" not in desk.called and desk.directory.writes == 0


async def test_the_ticket_is_read_before_a_planner_is_chosen(tmp_path: Path) -> None:
    desk = AgentDesk(tmp_path, LEAVER)
    await desk.agent_run()
    assert desk.called[:2] == ["get_request", "plan_leaver"]


@pytest.mark.parametrize("answer", [FITS, OTHER_TOPIC])
async def test_without_a_type_no_planner_is_ever_called(
    tmp_path: Path, answer: TicketReading
) -> None:
    desk = AgentDesk(tmp_path)
    desk.tickets.set_fields("HR-1", TicketFields())
    desk.answer = answer
    report = await desk.agent_run()
    assert report.outcome is (Outcome.OTHER_TOPIC if answer.other_topic else Outcome.ASKED)
    assert not [name for name in desk.called if name.startswith("plan_")]
    assert ("joiner or a leaver?" in desk.comments[0]) is not answer.other_topic


async def test_questions_of_the_server_are_asked_without_a_model_call(tmp_path: Path) -> None:
    desk = AgentDesk(tmp_path)
    desk.set_form(role=None)
    assert (await desk.agent_run()).outcome is Outcome.ASKED
    assert desk.llm.calls == [] and "Which role" in desk.comments[0]


@pytest.mark.parametrize("answer", [ROLE, OTHER_TOPIC])
async def test_a_text_that_does_not_fit_stops_the_plan(
    tmp_path: Path, answer: TicketReading
) -> None:
    desk = AgentDesk(tmp_path)
    desk.answer = answer
    await desk.agent_run()
    assert "post_plan" not in desk.called
    (comment,) = desk.comments
    assert "Plan for" not in comment


async def test_a_corrected_ticket_is_planned_on_the_next_run(tmp_path: Path) -> None:
    desk = AgentDesk(tmp_path)
    desk.answer = ROLE
    await desk.agent_run()
    await desk.agent_run()
    assert len(desk.comments) == 1  # asked once, although it ran twice
    desk.answer = FITS
    assert (await desk.agent_run()).waiting_for == "approval"
    assert len(desk.comments) == 2


@pytest.mark.parametrize(
    "answer",
    [
        LLMError("no answer for secret ticket text"),
        TimeoutError("secret ticket text"),
        TicketReading(other_topic=False, contradicts=(FormField.UPN,)),  # that field is blank
    ],
)
async def test_without_a_usable_answer_nothing_is_posted_and_a_later_run_goes_on(
    tmp_path: Path, answer: TicketReading | Exception
) -> None:
    desk = AgentDesk(tmp_path)
    desk.answer = answer
    with pytest.raises(AgentStop) as stop:
        await desk.agent_run()
    assert "secret" not in repr(stop.value)
    assert desk.comments == ()
    desk.answer = FITS
    assert (await desk.agent_run()).waiting_for == "approval"


async def test_the_model_sees_text_and_form_and_one_call_is_enough(tmp_path: Path) -> None:
    desk = AgentDesk(tmp_path)
    await desk.agent_run()
    desk.approve()
    await desk.agent_run()
    ((system, user),) = desk.llm.calls
    assert TICKET_TEXT in user and "Lena Neu" in user and TICKET_TEXT not in system


async def test_a_form_that_changes_all_the_time_stops_the_run(tmp_path: Path) -> None:
    desk = AgentDesk(tmp_path)
    days: list[int] = []

    def edit_the_form(name: str) -> None:
        if name == "post_plan":
            days.append(len(days) + 1)
            desk.set_form(start_date=f"2027-03-{days[-1]:02d}")

    desk.on_call = edit_the_form
    with pytest.raises(AgentStop, match="TICKET_KEEPS_CHANGING"):
        await desk.agent_run()
    assert len(days) == 4 and desk.comments == ()


async def test_a_form_completed_while_the_agent_asks_is_planned(tmp_path: Path) -> None:
    desk = AgentDesk(tmp_path)
    desk.set_form(role=None)
    desk.on_call = lambda name: desk.set_form() if name == "post_questions" else None
    assert (await desk.agent_run()).waiting_for == "approval"


@pytest.mark.parametrize("key", ["Lena Neu", "hr-1", "HR-1/../x", ""])
async def test_only_a_ticket_key_gets_into_the_file(tmp_path: Path, key: str) -> None:
    desk = AgentDesk(tmp_path)
    async with Client(desk.app()) as client:
        async with open_agent(McpRequestServer(client), desk.llm, desk.file, MATRIX) as agent:
            with pytest.raises(ValueError, match="not a valid issue key"):
                await agent.run(key)


async def test_a_server_that_does_not_answer_stops_the_run(tmp_path: Path) -> None:
    desk = AgentDesk(tmp_path)

    def gone(name: str) -> None:
        if name == "post_plan":
            raise ConnectionError("max.muster was here")

    desk.on_call = gone
    with pytest.raises(AgentStop) as stop:
        await desk.agent_run()
    assert "max.muster" not in repr(stop.value)
    desk.on_call = lambda _name: None
    assert (await desk.agent_run()).waiting_for == "approval"
    assert len(desk.llm.calls) == 1  # the finished part is not done again
