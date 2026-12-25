# Copyright 2026 Golam Sarowar Jahan Rifat
# SPDX-License-Identifier: Apache-2.0

from collections.abc import Mapping
from datetime import date, datetime
from enum import StrEnum
from graphlib import CycleError, TopologicalSorter
from types import MappingProxyType
from typing import Self

from pydantic import Field, field_serializer, field_validator, model_validator

from .base import FrozenModel
from .request import RequestType


class StepKind(StrEnum):
    """Everything a plan may do. There is deliberately no delete kind: users are only disabled."""

    CREATE_USER = "create_user"
    SET_USAGE_LOCATION = "set_usage_location"
    ADD_GROUP = "add_group"
    ASSIGN_LICENSE = "assign_license"
    CREATE_SUBTASK = "create_subtask"
    DISABLE_USER = "disable_user"
    REVOKE_SESSIONS = "revoke_sessions"
    REMOVE_GROUP = "remove_group"
    REMOVE_LICENSE = "remove_license"


class StepStatus(StrEnum):
    PENDING = "pending"
    RUNNING = "running"  # one call reserved it and has not finished
    DONE = "done"
    SIMULATED = "simulated"  # dry run: nothing was changed
    FAILED = "failed"  # may be tried again
    BLOCKED = "blocked"  # never tried again, a person has to look
    ROLLED_BACK = "rolled_back"


class Step(FrozenModel):
    """One action. Reversibility and risk are not fields: server code derives them from the kind."""

    id: str = Field(min_length=1)
    kind: StepKind
    target: str = Field(min_length=1)
    params: Mapping[str, str] = Field(default_factory=dict)
    depends_on: tuple[str, ...] = ()
    status: StepStatus = StepStatus.PENDING

    @field_validator("params")
    @classmethod
    def _freeze_params(cls, value: Mapping[str, str]) -> Mapping[str, str]:
        """A read-only copy, so a step cannot change after it was hashed and approved."""
        return MappingProxyType(dict(value))

    @field_serializer("params")
    def _dump_params(self, value: Mapping[str, str]) -> dict[str, str]:
        return dict(value)


class Plan(FrozenModel):
    plan_id: str = Field(min_length=1)
    issue_key: str = Field(min_length=1)
    type: RequestType
    role: str | None = Field(default=None, min_length=1)  # set by the server, part of the hash
    start_date: date | None = None  # first working day, required for a joiner
    end_date: date | None = None  # last working day, required for a leaver
    form_hash: str = Field(min_length=1)  # the request form this plan was made from
    steps: tuple[Step, ...]
    created_at: datetime

    @model_validator(mode="after")
    def _has_its_day(self) -> Self:
        """Without the day nothing could tell that a step runs too early."""
        needed = "start_date" if self.type is RequestType.JOINER else "end_date"
        if getattr(self, needed) is None:
            raise ValueError(f"a {self.type} plan needs {needed}")
        return self

    @model_validator(mode="after")
    def _check_step_graph(self) -> Self:
        ids = [step.id for step in self.steps]
        if len(set(ids)) != len(ids):
            raise ValueError("duplicate step ids")
        for step in self.steps:
            if step.id in step.depends_on:
                raise ValueError(f"step {step.id} depends on itself")
            if not set(step.depends_on) <= set(ids):
                raise ValueError(f"step {step.id} has an unknown dependency")
        try:
            TopologicalSorter({step.id: step.depends_on for step in self.steps}).prepare()
        except CycleError:
            raise ValueError("steps depend on each other in a cycle") from None
        return self


class StoredPlan(FrozenModel):
    """A plan as the store keeps it, with the hash the server computed when it was saved."""

    plan: Plan
    plan_hash: str = Field(min_length=1)
