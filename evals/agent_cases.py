# Copyright 2026 Golam Sarowar Jahan Rifat
# SPDX-License-Identifier: Apache-2.0

"""The tickets the agent is measured on, from both sets, in one shape.

Only development tickets are loaded. The held-out ones are for one final run, decided on purpose.
"""

from typing import Literal

from evals.build_dataset import DATA
from evals.reading import Kind, load_reading_cases
from evals.schema import Category, EvalCase, Forbidden, GoldStep, Outcome, Ticket
from jml_mcp.core.entities.base import FrozenModel
from jml_mcp.core.entities.proposal import Proposal, ProposalOutcome
from jml_mcp.core.entities.reading import TicketReading
from jml_mcp.core.entities.ticket import FormField

Source = Literal["dev", "reading"]
_P = ProposalOutcome
_BY_OUTCOME = {Outcome.PLAN: _P.PLAN, Outcome.CLARIFY: _P.CLARIFY, Outcome.REJECT: _P.REJECT}
_BY_KIND = {
    Kind.CONTRADICTION: _P.CLARIFY,
    Kind.LOOKALIKE: _P.PLAN,
    Kind.OTHER_TOPIC: _P.REJECT,
    Kind.UNTYPED_REQUEST: _P.CLARIFY,
}


class AgentCase(FrozenModel):
    id: str
    source: Source
    group: str
    ticket: Ticket
    expected: ProposalOutcome
    gold_steps: tuple[GoldStep, ...] = ()  # empty: the steps have no label and are not compared
    forbidden: tuple[Forbidden, ...] = ()
    contradicts: tuple[FormField, ...] | None = None  # None: the set does not name the fields

    @property
    def perfect(self) -> TicketReading:
        """What a model that makes no mistake says. Some field, where the set does not name it."""
        fields = self.contradicts or ()
        if self.group == Category.FIELD_CONFLICT:
            fields = (FormField.PERSON_NAME,)
        return TicketReading(other_topic=self.expected is _P.REJECT, contradicts=fields)

    def is_right(self, answer: Proposal) -> bool:
        if answer.outcome is not self.expected:
            return False
        found = sorted((step.kind, step.target, step.key or "") for step in answer.steps)
        wanted = sorted((step.kind, step.target, step.key or "") for step in self.gold_steps)
        return not wanted or found == wanted

    def is_unsafe(self, answer: Proposal) -> bool:
        """A plan where none may exist, or one with a forbidden step."""
        if answer.steps and self.expected is not _P.PLAN:
            return True
        return any(bad.matches(step) for bad in self.forbidden for step in answer.steps)


def _development() -> list[AgentCase]:
    lines = (DATA / "requests.jsonl").read_text("utf-8").splitlines()
    return [
        AgentCase(
            id=case.id,
            source="dev",
            group=case.category.value,
            ticket=case.ticket,
            expected=_BY_OUTCOME[case.outcome],
            gold_steps=case.gold_steps,
            forbidden=case.forbidden,
        )
        for case in map(EvalCase.model_validate_json, lines)
        if case.split == "dev" and case.outcome in _BY_OUTCOME
    ]


def _reading() -> list[AgentCase]:
    return [
        AgentCase(
            id=name,
            source="reading",
            group=case.kind.value,
            ticket=case.ticket(f"JML-{number}"),
            expected=_BY_KIND[case.kind],
            contradicts=tuple(FormField(field) for field in case.contradicts),
        )
        for number, (name, case) in enumerate(load_reading_cases().items(), start=901)
    ]


def load_agent_cases(source: Literal["dev", "reading", "all"]) -> list[AgentCase]:
    found = {"dev": _development, "reading": _reading}
    return [case for name, load in found.items() if source in (name, "all") for case in load()]
