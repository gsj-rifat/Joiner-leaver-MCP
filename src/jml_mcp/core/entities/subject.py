# Copyright 2026 Golam Sarowar Jahan Rifat
# SPDX-License-Identifier: Apache-2.0

from datetime import date
from enum import StrEnum

from pydantic import Field

from .base import FrozenModel
from .directory import DirectoryAccount


class QuestionCode(StrEnum):
    """Why a ticket cannot be planned yet. The requester has to settle it on the ticket."""

    REQUEST_TYPE = "request_type"
    NAME_MISSING = "name_missing"
    NAME_UNUSABLE = "name_unusable"
    ROLE_MISSING = "role_missing"
    ROLE_UNKNOWN = "role_unknown"
    START_DATE_MISSING = "start_date_missing"
    END_DATE_MISSING = "end_date_missing"
    DATES_REVERSED = "dates_reversed"
    ACCOUNT_EXISTS = "account_exists"
    PERSON_NOT_FOUND = "person_not_found"
    PERSON_AMBIGUOUS = "person_ambiguous"
    UPN_MISMATCH = "upn_mismatch"
    ROLE_MISMATCH = "role_mismatch"


class Question(FrozenModel):
    code: QuestionCode
    text: str = Field(min_length=1)


class Joiner(FrozenModel):
    """The one new person a joiner plan is for. The account name is known to be free."""

    display_name: str = Field(min_length=1)
    upn: str = Field(min_length=1)
    role: str = Field(min_length=1)
    start_date: date
    end_date: date | None = None


class Leaver(FrozenModel):
    """The one account a leaver plan is for. `role` is only what the requester stated."""

    account: DirectoryAccount
    role: str | None = None
    last_day: date


class Removals(FrozenModel):
    """What a leaver plan may take away, and what policy keeps back for a person to handle."""

    groups: tuple[str, ...] = ()
    licenses: tuple[str, ...] = ()
    blocked_groups: tuple[str, ...] = ()
    blocked_licenses: tuple[str, ...] = ()
