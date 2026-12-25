# Copyright 2026 Golam Sarowar Jahan Rifat
# SPDX-License-Identifier: Apache-2.0

from jml_mcp.core.entities.approval import ApprovalRecord
from jml_mcp.core.entities.plan import Plan
from jml_mcp.core.entities.policy import PolicySettings, Violation, ViolationCode
from jml_mcp.core.logic.identity import normalize_id
from jml_mcp.core.logic.plan_hash import plan_hash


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


def binding_violations(approval: ApprovalRecord, plan: Plan) -> list[Violation]:
    """An approval covers one plan with one content, made from the form the ticket still has."""
    found = []
    if approval.approved_plan_id != plan.plan_id:
        message = "the approval is for another plan"
        found.append(Violation(code=ViolationCode.PLAN_MISMATCH, message=message))
    if approval.approved_hash != plan_hash(plan):
        message = "plan changed after approval"
        found.append(Violation(code=ViolationCode.HASH_MISMATCH, message=message))
    if approval.form_hash != plan.form_hash:
        message = "the request form changed since the plan was made. Plan again and get an approval"
        found.append(Violation(code=ViolationCode.FORM_CHANGED, message=message))
    return found
