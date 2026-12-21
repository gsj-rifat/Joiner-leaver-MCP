# Copyright 2026 Golam Sarowar Jahan Rifat
# SPDX-License-Identifier: Apache-2.0

import unicodedata
from datetime import date

from jml_mcp.core.entities.config import Role, RoleMatrix
from jml_mcp.core.entities.directory import DirectoryAccount
from jml_mcp.core.entities.request import RequestType
from jml_mcp.core.entities.subject import Joiner, Question, QuestionCode
from jml_mcp.core.entities.ticket import TicketFields
from jml_mcp.core.logic.person_name import account_upn
from jml_mcp.core.logic.questions import ask

_Q = QuestionCode


def _name_codes(name: str | None, upn: str | None, taken: bool) -> list[QuestionCode]:
    if not name:
        return [_Q.NAME_MISSING]
    if upn is None:
        return [_Q.NAME_UNUSABLE]
    return [_Q.ACCOUNT_EXISTS] if taken else []


def _role_codes(role: str | None, spec: Role | None) -> list[QuestionCode]:
    if not role:
        return [_Q.ROLE_MISSING]
    return [_Q.ROLE_UNKNOWN] if spec is None else []


def _date_codes(start: date | None, end: date | None, end_needed: bool) -> list[QuestionCode]:
    codes = [] if start else [_Q.START_DATE_MISSING]
    if end is None and end_needed:
        codes.append(_Q.END_DATE_MISSING)
    if start and end and end < start:
        codes.append(_Q.DATES_REVERSED)
    return codes


def resolve_joiner(
    fields: TicketFields, matrix: RoleMatrix, upn_domain: str, existing: DirectoryAccount | None
) -> Joiner | tuple[Question, ...]:
    """The person to plan for, or every question that has to be settled first (ADR-013).

    `existing` is what the directory holds for `account_upn` of the name, and must be None. The
    planner would otherwise give the new person's groups to someone who already works here.
    """
    name, role, start, end = fields.person_name, fields.role, fields.start_date, fields.end_date
    upn = account_upn(name, upn_domain) if name else None
    spec = matrix.roles.get(role) if role else None
    codes = [] if fields.request_type is RequestType.JOINER else [_Q.REQUEST_TYPE]
    codes += _name_codes(name, upn, taken=existing is not None)
    codes += _role_codes(role, spec)
    codes += _date_codes(start, end, end_needed=spec is not None and spec.requires_end_date)
    if codes or not name or upn is None or not role or start is None:
        return tuple(ask(code) for code in codes)
    display_name = " ".join(unicodedata.normalize("NFC", name).split())
    return Joiner(display_name=display_name, upn=upn, role=role, start_date=start, end_date=end)
