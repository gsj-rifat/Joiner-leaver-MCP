# Copyright 2026 Golam Sarowar Jahan Rifat
# SPDX-License-Identifier: Apache-2.0

"""How every PlanStore moves a step: one call reserves it, and only that call can finish it."""

import asyncio
from pathlib import Path

import pytest

from jml_mcp.core.entities.plan import StepStatus
from jml_mcp.core.interfaces.plans import PlanNotFound, PlanStore, StepNotFree

from ..factories import PlanFactory, StepFactory
from .test_plan_store_contract import STORE_FACTORIES, StoreFactory

S = StepStatus
FREE = [S.PENDING, S.FAILED, S.SIMULATED]
RESULTS = [S.DONE, S.SIMULATED, S.FAILED, S.BLOCKED]


@pytest.fixture(params=STORE_FACTORIES, ids=lambda factory: factory.__name__)
async def store(
    request: pytest.FixtureRequest,
    tmp_path: Path,
    make_plan: PlanFactory,
    make_step: StepFactory,
) -> PlanStore:
    """Holds plan-1 and plan-2, each with the steps s1 and s2."""
    factory: StoreFactory = request.param
    store = factory(tmp_path)
    for plan_id in ("plan-1", "plan-2"):
        await store.save(make_plan(plan_id=plan_id, steps=(make_step("s1"), make_step("s2"))))
    return store


async def _statuses(store: PlanStore, plan_id: str = "plan-1") -> list[StepStatus]:
    return [step.status for step in (await store.get(plan_id)).plan.steps]


async def _bring_to(store: PlanStore, status: StepStatus) -> None:
    """Move s1 of plan-1 to a status the way the executor would."""
    if status is not S.PENDING:
        await store.claim_step("plan-1", "s1", S.PENDING)
    if status not in (S.PENDING, S.RUNNING):
        await store.finish_step("plan-1", "s1", status)


@pytest.mark.parametrize("result", RESULTS)
async def test_a_reserved_step_gets_its_result_and_nothing_else_changes(
    store: PlanStore, result: StepStatus
) -> None:
    before = await store.get("plan-1")
    await store.claim_step("plan-1", "s1", S.PENDING)
    assert await _statuses(store) == [S.RUNNING, S.PENDING]
    await store.finish_step("plan-1", "s1", result)
    assert await _statuses(store) == [result, S.PENDING]
    assert await _statuses(store, "plan-2") == [S.PENDING, S.PENDING]
    assert (await store.get("plan-1")).plan_hash == before.plan_hash


@pytest.mark.parametrize("status", FREE)
async def test_a_failed_or_simulated_step_can_be_reserved_again(
    store: PlanStore, status: StepStatus
) -> None:
    await _bring_to(store, status)
    await store.claim_step("plan-1", "s1", status)
    assert (await _statuses(store))[0] is S.RUNNING


@pytest.mark.parametrize("status", [s for s in [*RESULTS, S.RUNNING] if s not in FREE])
async def test_a_step_that_ran_runs_or_is_blocked_cannot_be_reserved(
    store: PlanStore, status: StepStatus
) -> None:
    await _bring_to(store, status)
    for seen in S:
        with pytest.raises(StepNotFree):
            await store.claim_step("plan-1", "s1", seen)
    assert (await _statuses(store))[0] is status


async def test_a_step_that_moved_since_it_was_read_cannot_be_reserved(store: PlanStore) -> None:
    await _bring_to(store, S.FAILED)
    with pytest.raises(StepNotFree):
        await store.claim_step("plan-1", "s1", S.PENDING)
    assert (await _statuses(store))[0] is S.FAILED


async def test_only_one_of_many_calls_at_once_reserves_the_step(store: PlanStore) -> None:
    claims = (store.claim_step("plan-1", "s1", S.PENDING) for _ in range(5))
    results = await asyncio.gather(*claims, return_exceptions=True)
    assert results.count(None) == 1
    assert sum(isinstance(result, StepNotFree) for result in results) == 4


async def test_only_a_reserved_step_can_be_finished(store: PlanStore) -> None:
    with pytest.raises(StepNotFree):
        await store.finish_step("plan-1", "s1", S.DONE)
    assert (await _statuses(store))[0] is S.PENDING


@pytest.mark.parametrize("status", [s for s in S if s not in RESULTS])
async def test_a_step_cannot_finish_with_a_status_that_is_no_result(
    store: PlanStore, status: StepStatus
) -> None:
    await store.claim_step("plan-1", "s1", S.PENDING)
    with pytest.raises(ValueError, match="result"):
        await store.finish_step("plan-1", "s1", status)
    assert (await _statuses(store))[0] is S.RUNNING


@pytest.mark.parametrize(
    ("plan_id", "step_id"), [("plan-9", "s1"), ("plan-1", "s9"), ("plan-1", "9\ud800")]
)
async def test_an_unknown_plan_or_step_is_not_found_and_not_echoed(
    store: PlanStore, plan_id: str, step_id: str
) -> None:
    with pytest.raises(PlanNotFound) as raised:
        await store.claim_step(plan_id, step_id, S.PENDING)
    assert "9" not in str(raised.value)
