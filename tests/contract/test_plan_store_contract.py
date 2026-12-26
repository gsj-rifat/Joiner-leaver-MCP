# Copyright 2026 Golam Sarowar Jahan Rifat
# SPDX-License-Identifier: Apache-2.0

"""Behaviour every PlanStore must show. Add a new implementation to STORE_FACTORIES."""

import asyncio
from collections.abc import Callable
from pathlib import Path

import pytest

from jml_mcp.adapters.store.in_memory import InMemoryPlanStore
from jml_mcp.adapters.store.sqlite_db import Database
from jml_mcp.adapters.store.sqlite_plans import SqlitePlanStore
from jml_mcp.core.entities.plan import StepKind, StepStatus
from jml_mcp.core.interfaces.plans import PlanExists, PlanNotFound, PlanNotNew, PlanStore
from jml_mcp.core.logic.plan_hash import plan_hash

from ..factories import PlanFactory, StepFactory

StoreFactory = Callable[[Path], PlanStore]


def in_memory(folder: Path) -> PlanStore:
    return InMemoryPlanStore()


def sqlite(folder: Path) -> PlanStore:
    return SqlitePlanStore(Database(folder / "plans.db"))


RESULTS = (StepStatus.DONE, StepStatus.SIMULATED, StepStatus.FAILED, StepStatus.BLOCKED)
STORE_FACTORIES: list[StoreFactory] = [in_memory, sqlite]


@pytest.fixture(params=STORE_FACTORIES, ids=lambda factory: factory.__name__)
def store(request: pytest.FixtureRequest, tmp_path: Path) -> PlanStore:
    factory: StoreFactory = request.param
    return factory(tmp_path)


async def test_a_saved_plan_comes_back_whole_with_its_hash(
    store: PlanStore, make_plan: PlanFactory, make_step: StepFactory
) -> None:
    steps = (
        make_step("s1"),
        make_step("s2", StepKind.ADD_GROUP, params={"group": "Büro"}, depends_on=("s1",)),
    )
    plan = make_plan(steps=steps, role="sales")
    saved = await store.save(plan)
    assert saved.plan == plan and saved.plan_hash == plan_hash(plan)
    assert await store.get("plan-1") == saved


async def test_plans_are_kept_apart(store: PlanStore, make_plan: PlanFactory) -> None:
    first, second = make_plan(plan_id="plan-1"), make_plan(plan_id="plan-2", issue_key="JML-2")
    await store.save(first)
    await store.save(second)
    assert (await store.get("plan-1")).plan == first
    assert (await store.get("plan-2")).plan == second


@pytest.mark.parametrize("plan_id", ["plan-9", "PLAN-1", "plan-1 ", "", "\ud800", "plan-1\0"])
async def test_an_unknown_id_is_not_found_and_not_echoed(
    store: PlanStore, make_plan: PlanFactory, plan_id: str
) -> None:
    await store.save(make_plan())
    with pytest.raises(PlanNotFound) as raised:
        await store.get(plan_id)
    assert not plan_id or plan_id not in str(raised.value)


async def test_a_stored_plan_can_never_be_replaced(
    store: PlanStore, make_plan: PlanFactory, make_step: StepFactory
) -> None:
    original = make_plan()
    await store.save(original)
    changed = make_plan(steps=(make_step(target="other@test.example.com"),))
    for again in (changed, original):
        with pytest.raises(PlanExists):
            await store.save(again)
    assert (await store.get("plan-1")).plan == original


async def test_only_one_of_many_saves_at_once_wins(
    store: PlanStore, make_plan: PlanFactory, make_step: StepFactory
) -> None:
    plans = [make_plan(steps=(make_step(target=f"p{n}@test.example.com"),)) for n in range(5)]
    results = await asyncio.gather(*(store.save(p) for p in plans), return_exceptions=True)
    won = [result for result in results if not isinstance(result, BaseException)]
    assert len(won) == 1
    assert sum(isinstance(result, PlanExists) for result in results) == 4
    assert await store.get("plan-1") == won[0]


@pytest.mark.parametrize("status", [s for s in StepStatus if s is not StepStatus.PENDING])
async def test_a_new_plan_cannot_claim_a_step_already_ran(
    store: PlanStore, make_plan: PlanFactory, make_step: StepFactory, status: StepStatus
) -> None:
    """The hash leaves the status out, so a false `done` would unlock the steps that wait for it."""
    plan = make_plan(steps=(make_step("s1"), make_step("s2", status=status)))
    with pytest.raises(PlanNotNew):
        await store.save(plan)
    with pytest.raises(PlanNotFound):
        await store.get("plan-1")


async def test_the_same_content_again_gives_the_plan_stored_before(
    store: PlanStore, make_plan: PlanFactory
) -> None:
    first = await store.save_or_reuse(make_plan())
    assert first == await store.get("plan-1")
    assert await store.save_or_reuse(make_plan(plan_id="plan-2")) == first
    with pytest.raises(PlanNotFound):
        await store.get("plan-2")


async def test_other_content_is_another_plan(store: PlanStore, make_plan: PlanFactory) -> None:
    await store.save_or_reuse(make_plan())
    other = await store.save_or_reuse(make_plan(plan_id="plan-2", form_hash="form-2"))
    assert other.plan.plan_id == "plan-2"


async def test_only_the_newest_plan_of_a_ticket_is_reused(
    store: PlanStore, make_plan: PlanFactory
) -> None:
    """The first plan was replaced by the second, so its content comes back under a new id."""
    await store.save_or_reuse(make_plan())
    await store.save_or_reuse(make_plan(plan_id="plan-2", form_hash="form-2"))
    assert (await store.save_or_reuse(make_plan(plan_id="plan-3"))).plan.plan_id == "plan-3"


async def test_the_newest_plan_is_told_apart_by_ticket(
    store: PlanStore, make_plan: PlanFactory
) -> None:
    assert await store.newest_id("JML-1") is None
    for plan_id, issue_key in (("plan-b", "JML-1"), ("plan-a", "JML-1"), ("plan-c", "JML-2")):
        await store.save(make_plan(plan_id=plan_id, issue_key=issue_key))
    assert await store.newest_id("JML-1") == "plan-a"
    assert await store.newest_id("JML-2") == "plan-c"
    assert await store.newest_id("jml-1") is None


async def test_a_started_plan_stays_the_newest(store: PlanStore, make_plan: PlanFactory) -> None:
    for plan_id in ("plan-1", "plan-2"):
        await store.save(make_plan(plan_id=plan_id))
    await store.claim_step("plan-1", "s1", StepStatus.PENDING)
    assert await store.newest_id("JML-1") == "plan-2"


@pytest.mark.parametrize("result", [None, *RESULTS])
async def test_a_plan_somebody_started_is_not_reused(
    store: PlanStore, make_plan: PlanFactory, make_step: StepFactory, result: StepStatus | None
) -> None:
    """One started step is enough, whichever it is. Its plan has a history of its own."""
    steps = (make_step("s1"), make_step("s2"))
    await store.save_or_reuse(make_plan(steps=steps))
    await store.claim_step("plan-1", "s2", StepStatus.PENDING)
    if result is not None:
        await store.finish_step("plan-1", "s2", result)
    fresh = await store.save_or_reuse(make_plan(plan_id="plan-2", steps=steps))
    assert fresh.plan.plan_id == "plan-2"
    assert {step.status for step in fresh.plan.steps} == {StepStatus.PENDING}


async def test_of_two_unstarted_twins_the_newest_is_reused(
    store: PlanStore, make_plan: PlanFactory
) -> None:
    for plan_id in ("plan-b", "plan-a"):
        await store.save(make_plan(plan_id=plan_id))
    assert (await store.save_or_reuse(make_plan(plan_id="plan-c"))).plan.plan_id == "plan-a"


async def test_many_equal_calls_at_once_store_one_plan(
    store: PlanStore, make_plan: PlanFactory
) -> None:
    plans = [make_plan(plan_id=f"plan-{number}") for number in range(5)]
    saved = await asyncio.gather(*(store.save_or_reuse(plan) for plan in plans))
    assert len({record.plan.plan_id for record in saved}) == 1


async def test_reuse_cannot_bring_in_a_step_that_claims_it_ran(
    store: PlanStore, make_plan: PlanFactory, make_step: StepFactory
) -> None:
    await store.save_or_reuse(make_plan())
    done = make_plan(plan_id="plan-2", steps=(make_step(status=StepStatus.DONE),))
    with pytest.raises(PlanNotNew):
        await store.save_or_reuse(done)
