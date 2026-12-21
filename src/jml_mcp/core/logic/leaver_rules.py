# Copyright 2026 Golam Sarowar Jahan Rifat
# SPDX-License-Identifier: Apache-2.0

from collections.abc import Sequence

from jml_mcp.core.entities.config import RoleMatrix
from jml_mcp.core.entities.directory import DirectoryAccount
from jml_mcp.core.entities.policy import PolicySettings
from jml_mcp.core.entities.request import RequestType
from jml_mcp.core.entities.subject import Leaver, Question, QuestionCode, Removals
from jml_mcp.core.entities.ticket import TicketFields
from jml_mcp.core.logic.questions import ask

_Q = QuestionCode


def _pick(
    fields: TicketFields, matches: Sequence[DirectoryAccount]
) -> DirectoryAccount | QuestionCode:
    """The one account meant. A UPN only chooses among people with the name, it never adds one."""
    if not fields.person_name:
        return _Q.NAME_MISSING
    if not matches:
        return _Q.PERSON_NOT_FOUND
    if fields.upn:
        wanted = fields.upn.casefold()
        named = [account for account in matches if account.upn.casefold() == wanted]
        return named[0] if len(named) == 1 else _Q.UPN_MISMATCH
    return matches[0] if len(matches) == 1 else _Q.PERSON_AMBIGUOUS


def resolve_leaver(
    fields: TicketFields, matrix: RoleMatrix, matches: Sequence[DirectoryAccount]
) -> Leaver | tuple[Question, ...]:
    """The account to plan for, or every question that has to be settled first (ADR-013).

    `matches` is everyone the directory has under the name in the ticket. A role is optional, but
    one that is stated must fit: the account has to hold all groups of that role.
    """
    picked, last_day = _pick(fields, matches), fields.end_date
    codes = []
    if fields.request_type is not RequestType.LEAVER:
        codes.append(_Q.REQUEST_TYPE)
    if isinstance(picked, QuestionCode):
        codes.append(picked)
    if fields.role:
        spec = matrix.roles.get(fields.role)
        if spec is None:
            codes.append(_Q.ROLE_UNKNOWN)
        elif not isinstance(picked, QuestionCode) and not set(spec.groups) <= picked.groups:
            codes.append(_Q.ROLE_MISMATCH)
    if last_day is None:
        codes.append(_Q.END_DATE_MISSING)
    if codes or isinstance(picked, QuestionCode) or last_day is None:
        return tuple(ask(code) for code in codes)
    return Leaver(account=picked, role=fields.role, last_day=last_day)


def leaver_removals(account: DirectoryAccount, settings: PolicySettings) -> Removals:
    """Everything the account holds, split by whether policy lets a plan remove it."""
    groups, licenses = settings.group_allowlist, settings.licenses
    return Removals(
        groups=tuple(sorted(account.groups & groups)),
        licenses=tuple(sorted(account.licenses & licenses)),
        blocked_groups=tuple(sorted(account.groups - groups)),
        blocked_licenses=tuple(sorted(account.licenses - licenses)),
    )
