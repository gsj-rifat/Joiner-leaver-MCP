# Copyright 2026 Golam Sarowar Jahan Rifat
# SPDX-License-Identifier: Apache-2.0

from abc import ABC, abstractmethod
from datetime import datetime

from jml_mcp.core.entities.approval import ApprovalRecord
from jml_mcp.core.entities.plan import Plan
from jml_mcp.core.entities.policy import PolicyDecision, PolicySettings, Violation


class PolicyEngine(ABC):
    """Safety rules for plans and step execution.

    Synchronous on purpose: pure computation, no I/O. Every implementation (Python now, Rust later)
    must pass the contract tests in tests/contract. The base class turns the server's clock into
    company time, so no implementation needs time zone data and none can get the zone wrong.
    """

    def __init__(self, settings: PolicySettings) -> None:
        self._settings = settings

    @abstractmethod
    def validate_plan(self, plan: Plan) -> tuple[Violation, ...]:
        """Static checks on a plan before it is shown for approval."""

    def check_execute(
        self,
        plan: Plan,
        step_id: str,
        approval: ApprovalRecord,
        requester_id: str,
        now: datetime,
    ) -> PolicyDecision:
        """Decide whether one step may run now. Evaluates every rule and reports all violations.

        `now` is the server's clock, never a value from a caller. It needs a time zone, any one.
        """
        if now.utcoffset() is None:
            raise ValueError("the current time needs a time zone")
        local_now = now.astimezone(self._settings.time_zone).replace(tzinfo=None)
        return self._check_execute(plan, step_id, approval, requester_id, local_now)

    @abstractmethod
    def _check_execute(
        self,
        plan: Plan,
        step_id: str,
        approval: ApprovalRecord,
        requester_id: str,
        local_now: datetime,
    ) -> PolicyDecision:
        """The decision itself. `local_now` is company time without a zone."""
