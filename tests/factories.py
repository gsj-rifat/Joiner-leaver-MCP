# Copyright 2026 Golam Sarowar Jahan Rifat
# SPDX-License-Identifier: Apache-2.0

"""Shared constants and type aliases for tests. The fixtures that use them live in conftest.py."""

from collections.abc import Callable
from datetime import UTC, date, datetime

from jml_mcp.core.entities.approval import ApprovalRecord
from jml_mcp.core.entities.plan import Plan, Step, StepKind
from jml_mcp.core.entities.policy import PolicySettings
from jml_mcp.core.entities.request import RequestType
from jml_mcp.core.interfaces.policy import PolicyEngine

USER = "max.muster@test.example.com"
DOMAIN = "test.example.com"
APPROVER = "acc-approver"
REQUESTER = "acc-requester"
CREATED_AT = datetime(2026, 12, 10, 9, 0, tzinfo=UTC)
APPROVED_AT = datetime(2026, 12, 10, 10, 0, tzinfo=UTC)
START_DATE = date(2027, 1, 4)
LAST_DAY = date(2027, 1, 31)
# The server clock, late enough for every step of a leaver plan, the hold period included.
TODAY = datetime(2027, 6, 1, 12, 0, tzinfo=UTC)

StepFactory = Callable[..., Step]
PlanFactory = Callable[..., Plan]
ApprovalFactory = Callable[..., ApprovalRecord]
EngineFactory = Callable[[PolicySettings], PolicyEngine]

# Written out here, not imported from step_kinds, so a wrong table in the code cannot hide.
LEAVER_ONLY_KINDS = frozenset(
    {
        StepKind.DISABLE_USER,
        StepKind.REVOKE_SESSIONS,
        StepKind.REMOVE_GROUP,
        StepKind.REMOVE_LICENSE,
    }
)


def plan_type_for(kind: StepKind) -> RequestType:
    """The plan type a single step of this kind belongs in."""
    return RequestType.LEAVER if kind in LEAVER_ONLY_KINDS else RequestType.JOINER
