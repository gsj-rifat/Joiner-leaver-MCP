# Copyright 2026 Golam Sarowar Jahan Rifat
# SPDX-License-Identifier: Apache-2.0

"""The office of the demo: the real server on the demo files, in memory, with a clock to turn."""

from dataclasses import dataclass, replace
from datetime import datetime

from fastmcp import FastMCP

from jml_mcp.adapters.files.yaml_config import load_tickets
from jml_mcp.adapters.jira.in_memory import InMemoryTicketProvider
from jml_mcp.core.entities.config import RoleMatrix
from jml_mcp.core.interfaces.directory import DirectoryReader
from jml_mcp.infrastructure.config import Settings
from jml_mcp.infrastructure.container import (
    build_approvals,
    build_directory,
    build_execution,
    build_planning,
    build_retriever,
    build_stores,
)
from jml_mcp.server import build_server


class DemoClock:
    """The server's clock. The demo turns it on, so that nobody has to wait for 30 days."""

    def __init__(self, now: datetime) -> None:
        self.now = now

    def __call__(self) -> datetime:
        return self.now


@dataclass(frozen=True)
class DemoOffice:
    app: FastMCP
    tickets: InMemoryTicketProvider  # the demo plays the people who use it
    directory: DirectoryReader
    clock: DemoClock
    roles: RoleMatrix


def build_office(clock: DemoClock, *, dry_run: bool) -> DemoOffice:
    """Everything is invented and lives in memory. No `.env`, no file, no outside service."""
    settings = Settings(_env_file=None, dry_run=dry_run, database_path=None)
    tickets = InMemoryTicketProvider(load_tickets(settings.config_dir / "demo_tickets.yaml"), clock)
    directory = build_directory(settings)
    plans, audit = build_stores(settings)
    planning = replace(build_planning(settings, tickets, directory.reader, plans), now=clock)
    execution = replace(build_execution(settings, tickets, directory, planning, audit), now=clock)
    app = build_server(
        tickets,
        directory.reader,
        planning,
        build_approvals(tickets, planning),
        build_retriever(settings.runbook_dir),
        execution,
    )
    return DemoOffice(app, tickets, directory.reader, clock, planning.matrix)
