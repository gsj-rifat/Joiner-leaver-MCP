# Copyright 2026 Golam Sarowar Jahan Rifat
# SPDX-License-Identifier: Apache-2.0

"""The agent process is killed before and after every call that has an effect, then run again."""

import asyncio
import sys
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from dataclasses import dataclass
from pathlib import Path

import uvicorn

from jml_mcp.agent.run import Outcome, RunReport
from jml_mcp.core.entities.reading import TicketReading
from jml_mcp.core.entities.ticket import FormField

from .agent_desk import FITS, AgentDesk
from .dying_agent import DIED
from .test_checkpoint_file import personal_data_in

ROOT = Path(__file__).resolve().parents[2]
CONFLICT = TicketReading(other_topic=False, contradicts=(FormField.ROLE,))
CASES = [
    (when, tool)
    for tool in ("plan_joiner", "post_plan", "post_questions", "execute_step", "post_result")
    for when in ("before", "after")
]


@dataclass(frozen=True)
class Recovered:
    report: RunReport
    comments: int
    done: list[str]
    writes: int
    plans: int
    leaked: set[str]
    model_calls: int  # by the recovering run


@asynccontextmanager
async def _served(desk: AgentDesk) -> AsyncIterator[str]:
    config = uvicorn.Config(desk.app().http_app(), port=0, log_level="critical")
    server = uvicorn.Server(config)
    task = asyncio.create_task(server.serve())
    while not server.started:  # noqa: ASYNC110 - uvicorn has no event for it
        await asyncio.sleep(0.01)
    try:
        yield f"http://127.0.0.1:{server.servers[0].sockets[0].getsockname()[1]}/mcp"
    finally:
        server.should_exit = server.force_exit = True
        await task


async def _die_and_recover(folder: Path, when: str, tool: str) -> Recovered:
    desk = AgentDesk(folder)
    desk.answer = CONFLICT if tool == "post_questions" else FITS
    if tool in ("execute_step", "post_result"):
        await desk.agent_run()
        desk.approve()
    async with _served(desk) as url:
        child = await asyncio.create_subprocess_exec(
            sys.executable,
            *("-m", "tests.agent.dying_agent", url, str(desk.file), when, tool),
            desk.answer.model_dump_json(),
            cwd=ROOT,
        )
        assert await child.wait() == DIED, (when, tool)
    leaked = personal_data_in(folder)
    report = await desk.agent_run()
    plans = len(desk.planning.plans._records)  # type: ignore[attr-defined]
    done, calls = await desk.done_steps(), len(desk.llm.calls)
    return Recovered(report, len(desk.comments), done, desk.directory.writes, plans, leaked, calls)


async def test_a_killed_agent_goes_on_without_repeating_any_effect(tmp_path: Path) -> None:
    """All cases in one test, a few at a time, because each one starts a process."""
    gate = asyncio.Semaphore(4)

    folders = [tmp_path / f"{when}_{tool}" for when, tool in CASES]
    for folder in folders:
        folder.mkdir()

    async def case(folder: Path, when: str, tool: str) -> Recovered:
        async with gate:
            return await _die_and_recover(folder, when, tool)

    results = await asyncio.gather(
        *(case(folder, *at) for folder, at in zip(folders, CASES, strict=True))
    )
    for (when, tool), found in zip(CASES, results, strict=True):
        name = f"killed {when} {tool}: {found}"
        assert found.plans == 1 and found.leaked == set(), name
        # The answer of the model was saved before the next call, so it is not paid for twice. In
        # the cases about executing, the one call is that of the run before the approval.
        assert found.model_calls == (0 if tool in ("post_plan", "post_questions") else 1), name
        if tool in ("execute_step", "post_result"):
            assert found.report.outcome is Outcome.FINISHED, name
            assert found.done == [f"s{n}" for n in range(1, 7)], name
            assert (found.comments, found.writes) == (2, 3), name
        else:
            wanted = Outcome.ASKED if tool == "post_questions" else Outcome.WAITING
            assert (found.report.outcome, found.comments, found.writes) == (wanted, 1, 0), name
