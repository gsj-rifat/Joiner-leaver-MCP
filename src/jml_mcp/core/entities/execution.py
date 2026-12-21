# Copyright 2026 Golam Sarowar Jahan Rifat
# SPDX-License-Identifier: Apache-2.0

from .audit import AuditEvent
from .base import FrozenModel
from .directory import ChangeOutcome
from .plan import StepKind, StepStatus
from .policy import PolicyMode


class StepRun(FrozenModel):
    """What one call of `execute_step` did. `simulated` means that nothing was changed."""

    issue_key: str
    plan_id: str
    step_id: str
    kind: StepKind
    status: StepStatus
    outcome: ChangeOutcome
    mode: PolicyMode


class StepState(FrozenModel):
    id: str
    kind: StepKind
    status: StepStatus


class PlanHistory(FrozenModel):
    """Where a plan stands, and every event of its execution in the order it was written."""

    plan_id: str
    issue_key: str
    steps: tuple[StepState, ...]
    events: tuple[AuditEvent, ...]
