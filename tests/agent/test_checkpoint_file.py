# Copyright 2026 Golam Sarowar Jahan Rifat
# SPDX-License-Identifier: Apache-2.0

"""What really is in the checkpoint file, and what it can do to the agent that reads it."""

from dataclasses import dataclass
from pathlib import Path

import pytest
from langgraph.checkpoint.serde.jsonplus import JsonPlusSerializer
from langsmith.utils import tracing_is_enabled
from pydantic import BaseModel

from jml_mcp.agent.errors import AgentStop
from jml_mcp.core.entities.reading import TicketReading
from jml_mcp.core.entities.ticket import FormField
from jml_mcp.core.interfaces.llm import LLMError
from jml_mcp.infrastructure.agent_container import checkpoint_serializer

from ..execution_desk import BOSS, LEAVER
from .agent_desk import FITS, AgentDesk, berlin_evening

# Names, accounts, people, text and what they get. None of it may be in the file.
PERSONAL = (
    *("lena", "max.muster", "max muster", "secret ticket text", "sales", "sku-a"),
    *("acc-keller", "acc-boss"),  # not "acc-" alone, a random checkpoint id can contain that
)


def personal_data_in(folder: Path) -> set[str]:
    """Searches the raw bytes of the file and of the files SQLite keeps next to it."""
    files = list(folder.glob("agent.db*"))
    assert files
    raw = b"".join(file.read_bytes() for file in files).lower()
    assert b"hr-1" in raw  # so the search looks at the right bytes
    return {word for word in PERSONAL if word.encode() in raw}


async def test_a_whole_request_leaves_no_personal_data(tmp_path: Path) -> None:
    desk = AgentDesk(tmp_path, LEAVER)
    desk.now = berlin_evening(1, 20)
    await desk.agent_run()
    assert personal_data_in(tmp_path) == set()
    desk.approve()
    await desk.agent_run()
    desk.now = berlin_evening(3, 2)
    await desk.agent_run()
    assert personal_data_in(tmp_path) == set()


async def test_questions_and_a_wrong_approver_leave_none_either(tmp_path: Path) -> None:
    desk = AgentDesk(tmp_path)
    desk.answer = TicketReading(other_topic=False, contradicts=(FormField.PERSON_NAME,))
    await desk.agent_run()
    desk.answer = FITS
    await desk.agent_run()
    desk.approve(by="acc-keller")
    await desk.agent_run()
    assert personal_data_in(tmp_path) == set()


@pytest.mark.parametrize("error", [LLMError("Lena Neu"), ValueError("secret ticket text")])
async def test_an_error_that_quotes_the_ticket_is_not_saved(
    tmp_path: Path, error: Exception
) -> None:
    desk = AgentDesk(tmp_path)
    desk.answer = error
    with pytest.raises(AgentStop):
        await desk.agent_run()
    assert personal_data_in(tmp_path) == set()


async def test_a_refused_or_lost_step_is_not_quoted(tmp_path: Path) -> None:
    desk = AgentDesk(tmp_path)
    await desk.agent_run()
    desk.approve()

    def withdraw_and_fail(name: str) -> None:
        if name == "execute_step" and desk.called.count(name) == 2:
            desk.tickets.set_status("HR-1", "Open", BOSS)
        if name == "post_result":
            raise RuntimeError("lena.neu@test.example.com")

    desk.on_call = withdraw_and_fail
    with pytest.raises(AgentStop):
        await desk.agent_run()
    assert personal_data_in(tmp_path) == set()


@dataclass
class Payload:
    """Stands for any class a tampered file could name."""

    value: str


def test_a_tampered_file_cannot_create_objects() -> None:
    saved = JsonPlusSerializer().dumps_typed(Payload("x"))
    assert isinstance(JsonPlusSerializer(allowed_msgpack_modules=True).loads_typed(saved), Payload)
    assert not isinstance(checkpoint_serializer().loads_typed(saved), Payload)


async def test_tracing_stays_off_even_if_the_environment_turns_it_on(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    for name in ("LANGSMITH_TRACING", "LANGCHAIN_TRACING_V2", "LANGSMITH_TRACING_V2"):
        monkeypatch.setenv(name, "true")
    seen: list[object] = []
    desk = AgentDesk(tmp_path)

    def look(_system: str, _user: str) -> BaseModel:
        seen.append(tracing_is_enabled())
        return FITS

    desk.llm._answer = look
    assert tracing_is_enabled()  # so the environment really asks for it
    await desk.agent_run()
    assert seen == [False]
