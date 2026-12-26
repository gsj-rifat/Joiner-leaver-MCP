# Copyright 2026 Golam Sarowar Jahan Rifat
# SPDX-License-Identifier: Apache-2.0

"""The base class checks what an implementation loads, so a changed record is never handed on."""

import pytest

from jml_mcp.core.entities.plan import Plan, StepStatus, StoredPlan
from jml_mcp.core.interfaces.plans import PlanCorrupted, PlanStore
from jml_mcp.core.logic.plan_hash import plan_hash

from ..factories import PlanFactory, StepFactory


class _Fixed(PlanStore):
    """A store whose record was changed behind its back."""

    def __init__(self, record: StoredPlan) -> None:
        self._record = record

    async def _insert(self, record: StoredPlan) -> None:
        raise AssertionError("not used")

    async def _insert_or_find(self, record: StoredPlan) -> str:
        raise AssertionError("not used")

    async def _newest_id(self, issue_key: str) -> str | None:
        raise AssertionError("not used")

    async def _load(self, plan_id: str) -> StoredPlan:
        return self._record

    async def _move_step(
        self, plan_id: str, step_id: str, seen: StepStatus, new: StepStatus
    ) -> None:
        raise AssertionError("not used")


def _record(plan: Plan, hashed: Plan) -> StoredPlan:
    return StoredPlan(plan=plan, plan_hash=plan_hash(hashed))


async def test_an_untouched_record_is_returned(make_plan: PlanFactory) -> None:
    record = _record(make_plan(), make_plan())
    assert await _Fixed(record).get("plan-1") == record


async def test_a_plan_that_no_longer_fits_its_hash_is_refused(
    make_plan: PlanFactory, make_step: StepFactory
) -> None:
    edited = make_plan(steps=(make_step(target="other@test.example.com"),))
    with pytest.raises(PlanCorrupted) as raised:
        await _Fixed(_record(edited, make_plan())).get("plan-1")
    assert "other" not in str(raised.value)


async def test_a_record_of_another_plan_is_refused(make_plan: PlanFactory) -> None:
    """The plan id is not in the hash, so the hash alone would not notice."""
    with pytest.raises(PlanCorrupted):
        await _Fixed(_record(make_plan(), make_plan())).get("plan-2")
