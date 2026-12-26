# Copyright 2026 Golam Sarowar Jahan Rifat
# SPDX-License-Identifier: Apache-2.0

from datetime import datetime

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
    """Where a step stands and what it waits for. `not_before` is None if no time holds it back."""

    id: str
    kind: StepKind
    status: StepStatus
    depends_on: tuple[str, ...]
    not_before: datetime | None


class PlanHistory(FrozenModel):
    """Where a plan stands, and every event of its execution in the order it was written.

    Compare `not_before` with `server_time`, the clock that decides, not with a clock of your own.
    `mode` is the server's mode now. A `simulated` step counts as done in dry run only.
    """

    plan_id: str
    issue_key: str
    mode: PolicyMode
    server_time: datetime
    steps: tuple[StepState, ...]
    events: tuple[AuditEvent, ...]
