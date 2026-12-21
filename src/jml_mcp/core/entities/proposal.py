# Copyright 2026 Golam Sarowar Jahan Rifat
# SPDX-License-Identifier: Apache-2.0

from enum import StrEnum

from .base import FrozenModel
from .plan import StepKind


class ProposalOutcome(StrEnum):
    PLAN = "plan"  # a complete plan for the ticket
    CLARIFY = "clarify"  # information is missing or ambiguous: ask the requester
    REJECT = "reject"  # outside joiner and leaver scope: decline


class ProposedStep(FrozenModel):
    """One step as a planner suggests it. `key` is the one param of its kind, for example the group,
    the licence or the full name of a new person.

    Every field is required, because the JSON schema is sent to the LLM and optional fields make
    its constrained decoding less reliable.
    """

    kind: StepKind
    target: str
    key: str | None


class Proposal(FrozenModel):
    """What a planner (LLM or not) answers for one ticket. A suggestion only: policy decides."""

    outcome: ProposalOutcome
    steps: tuple[ProposedStep, ...]
    message: str
