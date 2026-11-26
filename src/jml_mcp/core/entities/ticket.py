from datetime import datetime

from pydantic import Field

from .base import FrozenModel


class Ticket(FrozenModel):
    """A ticket as the ticket system holds it. `summary` and `description` are untrusted data."""

    issue_key: str = Field(min_length=1)
    summary: str
    description: str
    status: str = Field(min_length=1)
    reporter_id: str = Field(min_length=1)
    created: datetime
