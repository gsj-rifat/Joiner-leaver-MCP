# Copyright 2026 Golam Sarowar Jahan Rifat
# SPDX-License-Identifier: Apache-2.0

from jml_mcp.core.entities.approval import ApprovalRecord
from jml_mcp.core.entities.policy import PolicySettings, Violation, ViolationCode
from jml_mcp.core.logic.identity import normalize_id


def approval_violations(
    approval: ApprovalRecord, requester_id: str, settings: PolicySettings
) -> list[Violation]:
    """Rules about the approval itself. Granting is strict (exact match), denying is broad."""
    found: list[Violation] = []
    if approval.ticket_status != settings.approved_status:
        found.append(Violation(code=ViolationCode.NOT_APPROVED, message="ticket is not approved"))
    if approval.approver_id not in settings.allowed_approvers:
        found.append(
            Violation(code=ViolationCode.APPROVER_NOT_ALLOWED, message="approver is not allowed")
        )
    if normalize_id(approval.approver_id) == normalize_id(requester_id):
        found.append(
            Violation(code=ViolationCode.SELF_APPROVAL, message="approver is the requester")
        )
    return found
