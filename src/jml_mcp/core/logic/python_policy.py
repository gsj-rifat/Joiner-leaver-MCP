# Copyright 2026 Golam Sarowar Jahan Rifat
# SPDX-License-Identifier: Apache-2.0

from datetime import datetime

from jml_mcp.core.entities.approval import ApprovalRecord
from jml_mcp.core.entities.plan import Plan
from jml_mcp.core.entities.policy import (
    PolicyDecision,
    PolicyMode,
    Violation,
    ViolationCode,
)
from jml_mcp.core.interfaces.policy import PolicyEngine
from jml_mcp.core.logic.approval_rules import approval_violations
from jml_mcp.core.logic.plan_hash import plan_hash
from jml_mcp.core.logic.step_rules import dependency_violations, static_violations
from jml_mcp.core.logic.timing_rules import timing_violations


class PythonPolicyEngine(PolicyEngine):
    """Reference implementation. Pure functions over the entities, no I/O."""

    def validate_plan(self, plan: Plan) -> tuple[Violation, ...]:
        return tuple(
            violation
            for step in plan.steps
            for violation in static_violations(step, plan, self._settings)
        )

    def _check_execute(
        self,
        plan: Plan,
        step_id: str,
        approval: ApprovalRecord,
        requester_id: str,
        local_now: datetime,
    ) -> PolicyDecision:
        found = approval_violations(approval, requester_id, self._settings)
        if approval.approved_hash != plan_hash(plan):
            found.append(
                Violation(code=ViolationCode.HASH_MISMATCH, message="plan changed after approval")
            )
        step = next((candidate for candidate in plan.steps if candidate.id == step_id), None)
        if step is None:
            found.append(Violation(code=ViolationCode.UNKNOWN_STEP, message="step is not in plan"))
        else:
            found += static_violations(step, plan, self._settings)
            found += dependency_violations(plan, step, self._settings)
            found += timing_violations(step, plan, self._settings, local_now)
        mode = PolicyMode.DRY_RUN if self._settings.dry_run else PolicyMode.LIVE
        return PolicyDecision(mode=mode, violations=tuple(found))
