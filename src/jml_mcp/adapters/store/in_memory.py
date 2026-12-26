# Copyright 2026 Golam Sarowar Jahan Rifat
# SPDX-License-Identifier: Apache-2.0

from jml_mcp.core.entities.plan import StepStatus, StoredPlan
from jml_mcp.core.interfaces.plans import PlanExists, PlanNotFound, PlanStore, StepNotFree


class InMemoryPlanStore(PlanStore):
    """Keeps plans in memory for tests, demos and local runs. A restart loses all of them."""

    def __init__(self) -> None:
        self._records: dict[str, StoredPlan] = {}

    async def _insert(self, record: StoredPlan) -> None:
        # Nothing is awaited between the check and the write, so two saves cannot both pass.
        if record.plan.plan_id in self._records:
            raise PlanExists("a plan with this id is already stored")
        self._records[record.plan.plan_id] = record

    async def _insert_or_find(self, record: StoredPlan) -> str:
        # None of these calls pauses, so together they are still one step.
        plan_id = await self._newest_id(record.plan.issue_key)
        if plan_id is not None:
            known = self._records[plan_id]
            unstarted = all(step.status is StepStatus.PENDING for step in known.plan.steps)
            if known.plan_hash == record.plan_hash and unstarted:
                return plan_id
        await self._insert(record)
        return record.plan.plan_id

    async def _newest_id(self, issue_key: str) -> str | None:
        for plan_id, known in reversed(self._records.items()):
            if known.plan.issue_key == issue_key:
                return plan_id
        return None

    async def _load(self, plan_id: str) -> StoredPlan:
        try:
            return self._records[plan_id]
        except KeyError:
            raise PlanNotFound("no such plan") from None

    async def _move_step(
        self, plan_id: str, step_id: str, seen: StepStatus, new: StepStatus
    ) -> None:
        record = await self._load(plan_id)
        # `_load` never pauses, so nothing can move the step between the check and the write.
        step = next((step for step in record.plan.steps if step.id == step_id), None)
        if step is None:
            raise PlanNotFound("no such step")
        if step.status is not seen:
            raise StepNotFree("the step has another status")
        moved = step.model_copy(update={"status": new})
        steps = tuple(moved if other is step else other for other in record.plan.steps)
        plan = record.plan.model_copy(update={"steps": steps})
        self._records[plan_id] = record.model_copy(update={"plan": plan})
