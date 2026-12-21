# Copyright 2026 Golam Sarowar Jahan Rifat
# SPDX-License-Identifier: Apache-2.0

"""A small company and the parts the plan tools need, for tests of the tools and the server."""

from datetime import UTC, datetime, time
from zoneinfo import ZoneInfo

from jml_mcp.adapters.store.in_memory import InMemoryPlanStore
from jml_mcp.core.entities.config import OrgPolicy, Role, RoleMatrix
from jml_mcp.core.interfaces.directory import DirectoryReader
from jml_mcp.core.interfaces.tickets import TicketProvider, TicketSystem
from jml_mcp.core.logic.python_policy import PythonPolicyEngine
from jml_mcp.core.logic.settings_builder import build_policy_settings
from jml_mcp.tools.approval import Approvals
from jml_mcp.tools.plan import Planning

from .factories import DOMAIN

SALES = Role(
    names={}, aliases=(), groups=("GRP-Staff", "GRP-Sales"), license="SKU-A", hardware=("x",)
)
MATRIX = RoleMatrix(company="Test", roles={"sales": SALES})
POLICY = OrgPolicy(
    upn_domain=DOMAIN,
    usage_location="DE",
    allowed_approvers=("acc-boss",),
    hold_period_days=30,
    time_zone=ZoneInfo("Europe/Berlin"),
    leaver_cutoff=time(18),
    subtask_topics=("hardware", "device_return", "mailbox_handover"),
)
SETTINGS = build_policy_settings(MATRIX, POLICY)
NOW = datetime(2026, 12, 22, tzinfo=UTC)


def make_planning(tickets: TicketProvider, directory: DirectoryReader) -> Planning:
    return Planning(
        tickets=tickets,
        directory=directory,
        plans=InMemoryPlanStore(),
        engine=PythonPolicyEngine(SETTINGS),
        matrix=MATRIX,
        policy=POLICY,
        settings=SETTINGS,
        now=lambda: NOW,
    )


def make_approvals(planning: Planning, tickets: TicketSystem) -> Approvals:
    """Shares the plan store and the engine with the plan tools, as the container does."""
    return Approvals(
        tickets=tickets,
        directory=planning.directory,
        plans=planning.plans,
        engine=planning.engine,
        settings=planning.settings,
    )
