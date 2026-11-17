"""Shared constants and type aliases for tests. The fixtures that use them live in conftest.py."""

from collections.abc import Callable
from datetime import UTC, datetime

from jml_mcp.core.entities.approval import ApprovalRecord
from jml_mcp.core.entities.plan import Plan, Step
from jml_mcp.core.entities.policy import PolicySettings
from jml_mcp.core.interfaces.policy import PolicyEngine

USER = "max.muster@test.example.com"
DOMAIN = "test.example.com"
APPROVER = "acc-approver"
REQUESTER = "acc-requester"
CREATED_AT = datetime(2026, 12, 10, 9, 0, tzinfo=UTC)
APPROVED_AT = datetime(2026, 12, 10, 10, 0, tzinfo=UTC)

StepFactory = Callable[..., Step]
PlanFactory = Callable[..., Plan]
ApprovalFactory = Callable[..., ApprovalRecord]
EngineFactory = Callable[[PolicySettings], PolicyEngine]
