# Copyright 2026 Golam Sarowar Jahan Rifat
# SPDX-License-Identifier: Apache-2.0

from datetime import date
from enum import StrEnum

from pydantic import Field

from .base import FrozenModel


class RequestType(StrEnum):
    JOINER = "joiner"
    LEAVER = "leaver"


class Request(FrozenModel):
    """A normalised Jira request. All text fields are untrusted data."""

    issue_key: str = Field(min_length=1)
    type: RequestType
    person_name: str = Field(min_length=1)
    upn: str | None = None
    role: str | None = None
    manager_upn: str | None = None
    start_date: date | None = None
    end_date: date | None = None
    requester_id: str = Field(min_length=1)
    raw_text: str = ""
