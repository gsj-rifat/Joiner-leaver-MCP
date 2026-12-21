# Copyright 2026 Golam Sarowar Jahan Rifat
# SPDX-License-Identifier: Apache-2.0

from datetime import datetime
from enum import StrEnum

from pydantic import Field

from .base import FrozenModel


class AuditOutcome(StrEnum):
    ALLOWED = "allowed"  # written before the change, so a crash still leaves a trace
    DENIED = "denied"
    DONE = "done"
    ERROR = "error"


class AuditEvent(FrozenModel):
    event_id: str = Field(min_length=1)
    plan_id: str = Field(min_length=1)
    step_id: str | None = None
    timestamp: datetime
    actor: str = Field(min_length=1)
    action: str = Field(min_length=1)
    outcome: AuditOutcome
    reason: str = ""
    details: dict[str, str] = Field(default_factory=dict)
