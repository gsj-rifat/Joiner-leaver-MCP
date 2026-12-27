# Copyright 2026 Golam Sarowar Jahan Rifat
# SPDX-License-Identifier: Apache-2.0

from datetime import date, datetime
from enum import StrEnum

from pydantic import Field, field_validator

from jml_mcp.core.logic.issue_key import is_valid_issue_key

from .base import FrozenModel
from .request import RequestType


class FormField(StrEnum):
    """The names of the fields in `TicketFields`, for a caller that has to point at one."""

    REQUEST_TYPE = "request_type"
    PERSON_NAME = "person_name"
    ROLE = "role"
    START_DATE = "start_date"
    END_DATE = "end_date"
    UPN = "upn"


class TicketFields(FrozenModel):
    """What the requester filled in on the request form. A field left blank is None.

    The requester is not trusted more here than in the text. The fields only make clear which
    person and role are meant. Text is kept exactly as typed, and `role` may name a role that does
    not exist: the plan rules check both, so a bad value becomes a question, not a load failure.
    """

    request_type: RequestType | None = None
    person_name: str | None = None
    role: str | None = None
    start_date: date | None = None
    end_date: date | None = None
    upn: str | None = None  # settles which person is meant when a leaver shares a name

    @field_validator("person_name", "role", "upn")
    @classmethod
    def _blank_is_missing(cls, value: str | None) -> str | None:
        return value if value and not value.isspace() else None


class Ticket(FrozenModel):
    """A ticket as the ticket system holds it. The texts and the fields are untrusted data."""

    issue_key: str = Field(min_length=1)
    summary: str
    description: str
    status: str = Field(min_length=1)
    reporter_id: str = Field(min_length=1)
    created: datetime
    fields: TicketFields = TicketFields()

    @field_validator("issue_key")
    @classmethod
    def _key_is_jira_style(cls, value: str) -> str:
        if not is_valid_issue_key(value):
            raise ValueError("not a valid issue key, expected something like HR-142")
        return value
