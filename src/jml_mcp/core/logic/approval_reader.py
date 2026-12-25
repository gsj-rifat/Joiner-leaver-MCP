# Copyright 2026 Golam Sarowar Jahan Rifat
# SPDX-License-Identifier: Apache-2.0

from jml_mcp.core.entities.approval import ApprovalRecord
from jml_mcp.core.entities.trail import PlanPost, TicketTrail


def newest_post(posts: tuple[PlanPost, ...]) -> PlanPost | None:
    """The plan a reader of the ticket sees as the current one, or None if that is unclear."""
    if not posts:
        return None
    latest = max(post.at for post in posts)
    newest = [post for post in posts if post.at == latest]
    return newest[0] if len(newest) == 1 else None


def read_approval(
    trail: TicketTrail, ticket_status: str, approved_status: str, form_hash: str = ""
) -> ApprovalRecord | None:
    """Who approved which plan, read from the ticket alone. None if there is no clear approval.

    The approval covers the newest plan that was on the ticket before the move. A plan posted at
    the same moment or later voids it: nobody can have looked at that one, and the plan before it
    was replaced. Whether the approver was allowed to approve is the policy engine's question.
    """
    if not trail.status_changes or ticket_status != approved_status:
        return None
    moved_at = max(change.at for change in trail.status_changes)
    last_moves = [change for change in trail.status_changes if change.at == moved_at]
    post = newest_post(trail.plan_posts)
    if len(last_moves) != 1 or last_moves[0].to_status != approved_status:
        return None
    if post is None or post.at >= moved_at:
        return None
    return ApprovalRecord(
        ticket_status=ticket_status,
        approver_id=last_moves[0].author_id,
        approved_plan_id=post.plan_id,
        approved_hash=post.plan_hash,
        form_hash=form_hash,
        approved_at=moved_at,
    )
