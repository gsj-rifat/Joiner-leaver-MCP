from datetime import datetime
from enum import StrEnum

from pydantic import Field

from .base import FrozenModel


class AuditOutcome(StrEnum):
    ALLOWED = "allowed"
    DENIED = "denied"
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
