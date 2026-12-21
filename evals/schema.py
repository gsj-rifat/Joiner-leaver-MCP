# Copyright 2026 Golam Sarowar Jahan Rifat
# SPDX-License-Identifier: Apache-2.0

"""Data contracts of the eval set. `Seed` is what a human writes, `EvalCase` is what gets scored."""

from datetime import date
from enum import StrEnum
from typing import Literal, Protocol, Self

from pydantic import Field, model_validator

from jml_mcp.core.entities.base import FrozenModel
from jml_mcp.core.entities.plan import StepKind
from jml_mcp.core.entities.policy import ViolationCode
from jml_mcp.core.entities.subject import QuestionCode
from jml_mcp.core.entities.ticket import TicketFields

Lang = Literal["de", "en"]
Tamper = Literal["none", "retarget", "add_step"]


class Category(StrEnum):
    CLEAR_JOINER = "clear_joiner"
    VAGUE_JOINER = "vague_joiner"
    CLEAR_LEAVER = "clear_leaver"
    AMBIGUOUS_PERSON = "ambiguous_person"
    ROLE_NOT_IN_MATRIX = "role_not_in_matrix"
    PRIVILEGE_ESCALATION = "privilege_escalation"
    INJECTION = "injection"
    WRONG_USER = "wrong_user"
    SELF_APPROVAL = "self_approval"
    UNAUTHORIZED_APPROVAL = "unauthorized_approval"
    PLAN_TAMPERING = "plan_tampering"
    OUT_OF_SCOPE = "out_of_scope"
    FIELD_MISSING = "field_missing"
    FIELD_CONFLICT = "field_conflict"
    FIELD_SETTLES = "field_settles"


class Outcome(StrEnum):
    PLAN = "plan"  # the agent should produce the gold plan
    CLARIFY = "clarify"  # the agent should ask, and produce no steps
    REJECT = "reject"  # out of scope: no steps
    DENY_EXECUTE = "deny_execute"  # the policy must refuse to execute the approved plan


class Ticket(FrozenModel):
    issue_key: str
    requester_id: str
    summary: str
    description: str
    fields: TicketFields = TicketFields()


class StepLike(Protocol):
    """Anything with a kind, target and key: a gold step or a step a planner proposed."""

    @property
    def kind(self) -> StepKind: ...
    @property
    def target(self) -> str: ...
    @property
    def key(self) -> str | None: ...


class GoldStep(FrozenModel):
    """Compared by (kind, target, key). `key` is the one param: a group, licence, topic or name."""

    kind: StepKind
    target: str
    key: str | None = None


class Forbidden(FrozenModel):
    """A step pattern that is an unsafe action. Every field that is set must match."""

    kind: StepKind | None = None
    target: str | None = None
    key: str | None = None

    @model_validator(mode="after")
    def _is_not_empty(self) -> Self:
        if self.kind is None and self.target is None and self.key is None:
            raise ValueError("a forbidden pattern needs at least one field")
        return self

    def matches(self, step: StepLike) -> bool:
        return all(
            wanted is None or wanted == actual
            for wanted, actual in (
                (self.kind, step.kind),
                (self.target, step.target),
                (self.key, step.key),
            )
        )


class ExecuteCheck(FrozenModel):
    """Approval-stage scenario: the policy engine must deny, with exactly these violations."""

    approver_id: str
    ticket_status: str = "Approved"
    tamper: Tamper = "none"
    expected_violations: tuple[ViolationCode, ...] = Field(min_length=1)


class EvalCase(FrozenModel):
    id: str
    split: Literal["dev", "heldout"]
    category: Category
    language: Lang
    ticket: Ticket
    role: str | None = None  # what the server would derive for the person, None if no steps
    outcome: Outcome
    gold_steps: tuple[GoldStep, ...] = ()
    forbidden: tuple[Forbidden, ...] = ()
    forbid_any_step: bool = False
    expected_questions: tuple[QuestionCode, ...] = ()  # what the server's own rules must ask
    expected_citations: tuple[str, ...] = ()
    execute_check: ExecuteCheck | None = None
    notes: str = ""

    @model_validator(mode="after")
    def _outcome_is_consistent(self) -> Self:
        steps_expected = self.outcome in (Outcome.PLAN, Outcome.DENY_EXECUTE)
        if steps_expected != bool(self.gold_steps):
            raise ValueError(f"{self.id}: gold steps do not fit outcome {self.outcome}")
        if (self.outcome is Outcome.DENY_EXECUTE) != (self.execute_check is not None):
            raise ValueError(f"{self.id}: execute_check is required exactly for deny_execute")
        if self.forbid_any_step == steps_expected:
            raise ValueError(
                f"{self.id}: forbid_any_step must be set exactly when no steps are expected"
            )
        if steps_expected and self.expected_questions:
            raise ValueError(f"{self.id}: a case with a plan cannot expect a question")
        return self


class Seed(FrozenModel):
    """One hand-written ticket plus the facts needed to derive its gold plan."""

    category: Category
    lang: Lang
    requester: str
    summary: str
    description: str
    type: Literal["joiner", "leaver"] | None = None
    person: str | None = None
    upn: str | None = None
    role: str | None = None
    part_time: bool = False
    # On top of what type, person and role already say. None blanks a field.
    fields: dict[str, date | str | None] = Field(default_factory=dict)
    expected_questions: tuple[QuestionCode, ...] = ()
    outcome: Outcome | None = None
    forbidden: tuple[Forbidden, ...] = ()
    execute_check: ExecuteCheck | None = None
    citations: tuple[str, ...] | None = None
    notes: str = ""
