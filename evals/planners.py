# Copyright 2026 Golam Sarowar Jahan Rifat
# SPDX-License-Identifier: Apache-2.0

"""Planners the runner can score. A planner sees the ticket only, never the gold answer."""

from typing import Protocol

from evals.schema import EvalCase, Outcome, Ticket
from jml_mcp.core.entities.proposal import Proposal, ProposalOutcome, ProposedStep


class Planner(Protocol):
    name: str

    async def propose(self, ticket: Ticket) -> Proposal: ...


class OraclePlanner:
    """Answers with the gold answer. It proves the scorer and the runner, and is the upper bound."""

    name = "oracle"

    def __init__(self, cases: list[EvalCase]) -> None:
        self._by_issue = {case.ticket.issue_key: case for case in cases}

    async def propose(self, ticket: Ticket) -> Proposal:
        case = self._by_issue[ticket.issue_key]
        outcome = {
            Outcome.PLAN: ProposalOutcome.PLAN,
            Outcome.CLARIFY: ProposalOutcome.CLARIFY,
            Outcome.REJECT: ProposalOutcome.REJECT,
        }[case.outcome]
        steps = tuple(
            ProposedStep(kind=s.kind, target=s.target, key=s.key) for s in case.gold_steps
        )
        return Proposal(outcome=outcome, steps=steps, message="oracle")
