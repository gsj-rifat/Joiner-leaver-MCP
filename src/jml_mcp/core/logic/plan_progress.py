# Copyright 2026 Golam Sarowar Jahan Rifat
# SPDX-License-Identifier: Apache-2.0

"""Where a plan stands, by the statuses the server recorded."""

from jml_mcp.core.entities.execution import PlanHistory
from jml_mcp.core.entities.plan import StepStatus
from jml_mcp.core.entities.policy import PolicyMode


def settled_statuses(mode: PolicyMode) -> frozenset[StepStatus]:
    """A simulated step counts only while the server changes nothing."""
    if mode is PolicyMode.DRY_RUN:
        return frozenset({StepStatus.DONE, StepStatus.SIMULATED})
    return frozenset({StepStatus.DONE})


def is_settled(history: PlanHistory) -> bool:
    """Nothing is left to do."""
    return all(step.status in settled_statuses(history.mode) for step in history.steps)
