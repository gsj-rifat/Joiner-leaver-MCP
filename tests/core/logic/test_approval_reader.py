# Copyright 2026 Golam Sarowar Jahan Rifat
# SPDX-License-Identifier: Apache-2.0

"""An approval covers the plan that was on the ticket when it was given, or it is no approval."""

from datetime import UTC, datetime, timedelta

import pytest

from jml_mcp.core.entities.approval import ApprovalRecord
from jml_mcp.core.entities.trail import PlanPost, StatusChange, TicketTrail
from jml_mcp.core.logic.approval_reader import read_approval

START = datetime(2026, 12, 22, 9, 0, tzinfo=UTC)
BOSS = "acc-boss"


def _at(minute: int) -> datetime:
    return START + timedelta(minutes=minute)


def _change(minute: int, status: str = "Approved", author: str = BOSS) -> StatusChange:
    return StatusChange(at=_at(minute), author_id=author, to_status=status)


def _post(minute: int, plan_hash: str = "hash-a") -> PlanPost:
    return PlanPost(at=_at(minute), plan_id=f"plan-{plan_hash}", plan_hash=plan_hash)


def _read(
    changes: list[StatusChange], posts: list[PlanPost], status: str = "Approved"
) -> ApprovalRecord | None:
    trail = TicketTrail(status_changes=tuple(changes), plan_posts=tuple(posts))
    return read_approval(trail, status, "Approved", "form-now")


def test_the_approval_covers_the_plan_shown_before_it() -> None:
    assert _read([_change(5)], [_post(1)]) == ApprovalRecord(
        ticket_status="Approved",
        approver_id=BOSS,
        approved_plan_id="plan-hash-a",
        approved_hash="hash-a",
        form_hash="form-now",
        approved_at=_at(5),
    )


def test_of_several_plans_the_newest_one_is_approved_whatever_the_order_of_the_list() -> None:
    posts = [_post(3, "hash-b"), _post(1, "hash-a")]
    for given in (posts, posts[::-1]):
        record = _read([_change(5)], given)
        assert record is not None and record.approved_hash == "hash-b"


def test_the_latest_approver_counts_whatever_the_order_of_the_list() -> None:
    changes = [_change(9, author="acc-late"), _change(7, "Open"), _change(5)]
    for given in (changes, changes[::-1]):
        record = _read(given, [_post(1)])
        assert record is not None and record.approver_id == "acc-late"


@pytest.mark.parametrize("minute", [5, 6])
def test_a_plan_posted_with_or_after_the_approval_voids_it(minute: int) -> None:
    """Nobody can have looked at it, and the plan before it was replaced."""
    assert _read([_change(5)], [_post(1), _post(minute, "hash-b")]) is None


def test_an_approval_without_a_plan_on_the_ticket_is_none() -> None:
    assert _read([_change(5)], []) is None


@pytest.mark.parametrize(
    ("changes", "status"),
    [
        ([], "Approved"),  # the ticket was created in this status, so nobody approved it
        ([_change(5)], "Open"),
        ([_change(5), _change(6, "Open")], "Open"),
        ([_change(5), _change(6, "Open")], "Approved"),  # status and history disagree
        ([_change(5, "In Review")], "In Review"),
        ([_change(5, "approved")], "approved"),
        ([_change(5), _change(5, author="acc-other")], "Approved"),  # which one was last?
    ],
)
def test_anything_unclear_is_no_approval(changes: list[StatusChange], status: str) -> None:
    assert _read(changes, [_post(1)], status) is None


def test_two_different_plans_at_the_same_moment_are_unclear_too() -> None:
    assert _read([_change(5)], [_post(1, "hash-a"), _post(1, "hash-b")]) is None
