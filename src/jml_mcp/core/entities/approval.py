# Copyright 2026 Golam Sarowar Jahan Rifat
# SPDX-License-Identifier: Apache-2.0

from datetime import datetime

from .base import FrozenModel
from .policy import Violation


class ApprovalRecord(FrozenModel):
    """Approval facts read by the server from the ticket. Never supplied by the agent.

    `form_hash` is the request form as it is now, not as it was at the time of the approval.
    """

    ticket_status: str
    approver_id: str
    approved_plan_id: str = ""
    approved_hash: str
    form_hash: str = ""
    approved_at: datetime


class PostedPlan(FrozenModel):
    """The plan is on its ticket and waits for a person to approve it there."""

    issue_key: str
    plan_id: str
    plan_hash: str
    already_posted: bool


class ApprovalCheck(FrozenModel):
    """Whether a plan is approved right now, and every reason if it is not."""

    issue_key: str
    plan_id: str
    approved: bool
    reasons: tuple[Violation, ...] = ()
    approver_id: str | None = None
    approved_at: datetime | None = None
