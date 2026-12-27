# Copyright 2026 Golam Sarowar Jahan Rifat
# SPDX-License-Identifier: Apache-2.0

"""Who a request form is about, looked up in the directory. Shared by planning and asking."""

from jml_mcp.core.entities.config import RoleMatrix
from jml_mcp.core.entities.subject import Joiner, Leaver, Question
from jml_mcp.core.entities.ticket import TicketFields
from jml_mcp.core.interfaces.directory import DirectoryReader
from jml_mcp.core.logic.joiner_rules import resolve_joiner
from jml_mcp.core.logic.leaver_rules import resolve_leaver
from jml_mcp.core.logic.person_name import account_upn


async def find_joiner(
    directory: DirectoryReader, matrix: RoleMatrix, domain: str, fields: TicketFields
) -> Joiner | tuple[Question, ...]:
    upn = account_upn(fields.person_name or "", domain)
    existing = await directory.get_account(upn) if upn else None
    return resolve_joiner(fields, matrix, domain, existing)


async def find_leaver(
    directory: DirectoryReader, matrix: RoleMatrix, fields: TicketFields
) -> Leaver | tuple[Question, ...]:
    matches = await directory.find_by_name(fields.person_name) if fields.person_name else ()
    return resolve_leaver(fields, matrix, matches)
