# Copyright 2026 Golam Sarowar Jahan Rifat
# SPDX-License-Identifier: Apache-2.0

from collections.abc import Mapping
from datetime import date, datetime
from typing import Self

from pydantic import Field, model_validator

from .base import FrozenModel
from .plan import StepKind
from .request import RequestType
from .subject import Question


class DraftStep(FrozenModel):
    """A stored step as a reader sees it, with the reversibility that follows from its kind."""

    id: str
    kind: StepKind
    target: str
    params: Mapping[str, str]
    depends_on: tuple[str, ...]
    reversible: bool
    not_before: datetime | None  # in company time. None: may run as soon as the plan is approved


class PlanDraft(FrozenModel):
    """A stored plan that waits for approval, plus what an approver should know about it.

    The `not_removed` lists are information only. They are not stored and not part of the hash.
    """

    plan_id: str
    plan_hash: str
    type: RequestType
    role: str | None
    start_date: date | None = None
    end_date: date | None = None
    steps: tuple[DraftStep, ...] = Field(min_length=1)
    not_removed_groups: tuple[str, ...] = ()
    not_removed_licenses: tuple[str, ...] = ()


class PlanAnswer(FrozenModel):
    """What a plan tool answers: a stored plan, or the questions that have to be settled first."""

    issue_key: str
    plan: PlanDraft | None = None
    questions: tuple[Question, ...] = ()

    @model_validator(mode="after")
    def _is_one_of_the_two(self) -> Self:
        if (self.plan is None) != bool(self.questions):
            raise ValueError("an answer is either a plan or questions")
        return self
