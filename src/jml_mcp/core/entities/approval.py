from datetime import datetime

from .base import FrozenModel


class ApprovalRecord(FrozenModel):
    """Approval facts read by the server from the Jira changelog. Never supplied by the agent."""

    ticket_status: str
    approver_id: str
    approved_hash: str
    approved_at: datetime
