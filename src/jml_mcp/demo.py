# Copyright 2026 Golam Sarowar Jahan Rifat
# SPDX-License-Identifier: Apache-2.0

"""Watch the agent work on two invented tickets: `uv run python -m jml_mcp.demo [--write]`.

Agent, server and checkpoints are the real ones. The model is a script, and this file plays the
people: the requester and the approver. It needs no key and no network.
"""

import argparse
import asyncio
import sys
from datetime import date, datetime
from pathlib import Path
from tempfile import TemporaryDirectory
from zoneinfo import ZoneInfo

from fastmcp import Client

from jml_mcp.adapters.llm.scripted import ScriptedClient
from jml_mcp.adapters.server.mcp_client import McpRequestServer
from jml_mcp.core.entities.reading import TicketReading
from jml_mcp.core.entities.ticket import FormField
from jml_mcp.infrastructure.agent_container import open_agent
from jml_mcp.infrastructure.demo_container import DemoClock, DemoOffice, build_office

_BERLIN = ZoneInfo("Europe/Berlin")
_FITS = TicketReading(other_topic=False, contradicts=())
_WRONG_DATE = TicketReading(other_topic=False, contradicts=(FormField.START_DATE,))
_JOINER, _LEAVER = "lena.wagner@test.example.com", "felix.neumann@test.example.com"


def _say(text: str = "") -> None:
    sys.stdout.write(text + "\n")


class Demo:
    def __init__(self, office: DemoOffice, checkpoints: Path) -> None:
        self.office, self.checkpoints = office, checkpoints
        self.model = ScriptedClient([_WRONG_DATE, _FITS, _FITS])
        self.shown: dict[str, int] = {}

    async def agent(self, key: str) -> None:
        """One run with nothing left from the run before except the checkpoint file."""
        _say(f"\n[{self.office.clock.now:%Y-%m-%d %H:%M}] The agent runs for {key}.")
        async with (
            Client(self.office.app) as client,
            open_agent(
                McpRequestServer(client), self.model, self.checkpoints, self.office.roles
            ) as agent,
        ):
            report = await agent.run(key)
        comments = self.office.tickets.comments(key)
        for comment in comments[self.shown.get(key, 0) :]:
            _say("  New comment on the ticket:")
            _say("\n".join(f"  | {line}" for line in comment.splitlines()))
        self.shown[key] = len(comments)
        until = f" until {report.until.astimezone(_BERLIN):%Y-%m-%d %H:%M}" if report.until else ""
        waiting = f" for {report.waiting_for}{until}" if report.waiting_for else ""
        _say(f"  The run ends: {report.outcome}{waiting}")

    def person(self, key: str, who: str, status: str) -> None:
        _say(f"\n{who} moves {key} to {status}.")
        self.office.tickets.set_status(key, status, who)

    async def account(self, upn: str) -> None:
        found = await self.office.directory.get_account(upn)
        if found is None:
            _say(f"  {upn}: no account")
            return
        state = "enabled" if found.enabled else "disabled"
        holds = ", ".join(sorted(found.groups | found.licenses)) or "nothing"
        _say(f"  {upn}: {state}, holds {holds}")


async def _joiner(demo: Demo) -> None:
    _say("\n=== A joiner whose form contradicts the text ===")
    ticket = await demo.office.tickets.get_ticket("HR-101")
    slip = ticket.fields.model_copy(update={"start_date": date(2027, 3, 1)})
    demo.office.tickets.set_fields("HR-101", slip)
    _say("The text says 1 February. The requester typed 1 March into the form.")
    await demo.agent("HR-101")
    _say("\nThe requester corrects the form.")
    demo.office.tickets.set_fields("HR-101", ticket.fields)
    await demo.agent("HR-101")
    demo.person("HR-101", "acc-brandt", "Approved")
    _say("This person is not allowed to approve.")
    await demo.agent("HR-101")
    demo.person("HR-101", "acc-brandt", "Open")
    demo.person("HR-101", "acc-vogel", "Approved")
    await demo.agent("HR-101")
    await demo.account(_JOINER)


async def _leaver(demo: Demo) -> None:
    _say("\n=== A leaver whose access ends on the last day, and the licence 30 days later ===")
    await demo.agent("HR-102")
    demo.person("HR-102", "acc-vogel", "Approved")
    await demo.account(_LEAVER)
    for moment in (
        datetime(2027, 1, 20, 9, 30, tzinfo=_BERLIN),
        datetime(2027, 1, 31, 18, 5, tzinfo=_BERLIN),
        datetime(2027, 3, 2, 8, 0, tzinfo=_BERLIN),
    ):
        demo.office.clock.now = moment
        await demo.agent("HR-102")
        await demo.account(_LEAVER)


async def play(*, write: bool) -> None:
    clock = DemoClock(datetime(2027, 1, 20, 9, 0, tzinfo=_BERLIN))
    mode = "The invented directory is changed, in memory only." if write else "Dry run."
    _say(f"{mode} The model is a script with prepared answers, not a real one.")
    with TemporaryDirectory() as folder:
        demo = Demo(build_office(clock, dry_run=not write), Path(folder) / "agent.db")
        await _joiner(demo)
        await _leaver(demo)


def main() -> None:
    parser = argparse.ArgumentParser(prog="python -m jml_mcp.demo", description=__doc__)
    parser.add_argument(
        "--write", action="store_true", help="change the invented directory, in memory only"
    )
    asyncio.run(play(write=parser.parse_args().write))


if __name__ == "__main__":
    main()
