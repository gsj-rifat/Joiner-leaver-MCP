from datetime import datetime
from enum import StrEnum
from typing import Self

from pydantic import Field, model_validator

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


class Risk(StrEnum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"


class StepStatus(StrEnum):
    PENDING = "pending"
    DONE = "done"
    FAILED = "failed"
    ROLLED_BACK = "rolled_back"


class Step(FrozenModel):
    id: str = Field(min_length=1)
    kind: StepKind
    target: str = Field(min_length=1)
    params: dict[str, str] = Field(default_factory=dict)
    reversible: bool
    risk: Risk
    depends_on: tuple[str, ...] = ()
    status: StepStatus = StepStatus.PENDING


class Plan(FrozenModel):
    plan_id: str = Field(min_length=1)
    issue_key: str = Field(min_length=1)
    type: RequestType
    steps: tuple[Step, ...]
    created_at: datetime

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
        return self
