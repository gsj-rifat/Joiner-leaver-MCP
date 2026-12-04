from datetime import datetime

from pydantic import Field, field_validator

from jml_mcp.core.logic.issue_key import is_valid_issue_key

from .base import FrozenModel


class Ticket(FrozenModel):
    """A ticket as the ticket system holds it. `summary` and `description` are untrusted data."""

    issue_key: str = Field(min_length=1)
    summary: str
    description: str
    status: str = Field(min_length=1)
    reporter_id: str = Field(min_length=1)
    created: datetime

    @field_validator("issue_key")
    @classmethod
    def _key_is_jira_style(cls, value: str) -> str:
        if not is_valid_issue_key(value):
            raise ValueError("not a valid issue key, expected something like HR-142")
        return value
