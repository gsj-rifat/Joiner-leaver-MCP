# Copyright 2026 Golam Sarowar Jahan Rifat
# SPDX-License-Identifier: Apache-2.0

"""Behaviour every ApprovalTrail must show. Add a new implementation to TRAIL_FACTORIES."""

from collections.abc import Callable
from datetime import UTC, datetime

import pytest

from jml_mcp.adapters.jira.in_memory import InMemoryTicketProvider
from jml_mcp.core.entities.plan import StoredPlan
from jml_mcp.core.entities.ticket import Ticket
from jml_mcp.core.entities.trail import TicketTrail
from jml_mcp.core.interfaces.tickets import ApprovalTrail, TicketNotFound
from jml_mcp.core.logic.plan_hash import plan_hash

from ..factories import PlanFactory

TrailFactory = Callable[[list[Ticket]], ApprovalTrail]
TRAIL_FACTORIES: list[TrailFactory] = [InMemoryTicketProvider]


def _ticket(key: str) -> Ticket:
    return Ticket(
        issue_key=key,
        summary="s",
        description="d",
        status="Open",
        reporter_id="acc-keller",
        created=datetime(2026, 12, 11, tzinfo=UTC),
    )


@pytest.fixture(params=TRAIL_FACTORIES, ids=lambda factory: factory.__name__)
def trail(request: pytest.FixtureRequest) -> ApprovalTrail:
    factory: TrailFactory = request.param
    return factory([_ticket("JML-1"), _ticket("JML-2")])


def _stored(make_plan: PlanFactory, **overrides: object) -> StoredPlan:
    plan = make_plan(**overrides)
    return StoredPlan(plan=plan, plan_hash=plan_hash(plan))


async def test_an_untouched_ticket_has_an_empty_trail(trail: ApprovalTrail) -> None:
    assert await trail.get_trail("JML-1") == TicketTrail()


async def test_a_posted_plan_is_in_the_trail_of_its_own_ticket_only(
    trail: ApprovalTrail, make_plan: PlanFactory
) -> None:
    stored = _stored(make_plan)
    await trail.post_plan(stored, "the plan")
    (post,) = (await trail.get_trail("JML-1")).plan_posts
    assert (post.plan_id, post.plan_hash) == ("plan-1", stored.plan_hash)
    assert (await trail.get_trail("JML-2")).plan_posts == ()


async def test_later_posts_have_later_times(trail: ApprovalTrail, make_plan: PlanFactory) -> None:
    for number in range(5):
        await trail.post_plan(_stored(make_plan, plan_id=f"plan-{number}"), "the plan")
    posts = (await trail.get_trail("JML-1")).plan_posts
    times = [post.at for post in posts]
    assert len(set(times)) == 5 and times == sorted(times)


async def test_a_note_is_posted_once_while_it_is_the_newest_thing_on_the_ticket(
    trail: ApprovalTrail, make_plan: PlanFactory
) -> None:
    assert await trail.post_note("JML-1", "m-1", "a question")
    assert not await trail.post_note("JML-1", "m-1", "a question")
    assert await trail.post_note("JML-2", "m-1", "a question")
    await trail.post_plan(_stored(make_plan), "the plan")
    assert await trail.post_note("JML-1", "m-1", "a question")
    assert await trail.post_note("JML-1", "m-2", "another question")
    assert [note.marker for note in (await trail.get_trail("JML-1")).notes] == ["m-1", "m-1", "m-2"]


async def test_a_note_is_no_plan(trail: ApprovalTrail) -> None:
    await trail.post_note("JML-1", "plan-1", "looks like a plan")
    assert (await trail.get_trail("JML-1")).plan_posts == ()


@pytest.mark.parametrize("key", ["JML-99", "jml-1", "JML-1/comment", ""])
async def test_an_unknown_or_malformed_key_is_not_found(
    trail: ApprovalTrail, make_plan: PlanFactory, key: str
) -> None:
    with pytest.raises(TicketNotFound):
        await trail.get_trail(key)
    with pytest.raises(TicketNotFound):
        await trail.post_note(key, "m-1", "a question")
    if key:
        with pytest.raises(TicketNotFound):
            await trail.post_plan(_stored(make_plan, issue_key=key), "the plan")
