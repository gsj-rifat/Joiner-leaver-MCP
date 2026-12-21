# Copyright 2026 Golam Sarowar Jahan Rifat
# SPDX-License-Identifier: Apache-2.0

from abc import ABC, abstractmethod

from jml_mcp.core.entities.plan import Plan, StepStatus, StoredPlan
from jml_mcp.core.logic.plan_hash import plan_hash


class PlanStoreError(Exception):
    """The store could not do it. Never carries plan content or credentials."""


class PlanNotFound(PlanStoreError):
    """No plan with this id is stored."""


class PlanExists(PlanStoreError):
    """A plan with this id is already stored. A stored plan is never replaced."""


class PlanNotNew(PlanStoreError):
    """A step claims it already ran, which cannot be true for a plan that is only now saved."""


class StepNotFree(PlanStoreError):
    """The step is running, has run, is blocked, or moved since it was read."""


class PlanCorrupted(PlanStoreError):
    """The stored record is not the plan that was saved."""


_CLAIMABLE = frozenset({StepStatus.PENDING, StepStatus.FAILED, StepStatus.SIMULATED})
_RESULTS = frozenset({StepStatus.DONE, StepStatus.SIMULATED, StepStatus.FAILED, StepStatus.BLOCKED})


class PlanStore(ABC):
    """Keeps every plan with its hash, so an approval can be held against what was planned.

    The base class computes the hash and checks each record it loads, so no implementation can
    skip either and no caller can supply a hash. It checks no policy: that is the engine's job.
    """

    async def save(self, plan: Plan) -> StoredPlan:
        """Store a new plan. Raises `PlanExists` or `PlanNotNew`."""
        # The hash leaves the status out, so a false `done` would go unnoticed later.
        if any(step.status is not StepStatus.PENDING for step in plan.steps):
            raise PlanNotNew("a new plan may only hold pending steps")
        record = StoredPlan(plan=plan, plan_hash=plan_hash(plan))
        await self._insert(record)
        return record

    async def get(self, plan_id: str) -> StoredPlan:
        """Return the stored plan. Raises `PlanNotFound` or `PlanCorrupted`."""
        record = await self._load(plan_id)
        if record.plan.plan_id != plan_id or record.plan_hash != plan_hash(record.plan):
            raise PlanCorrupted("the stored plan does not match its id or hash")
        return record

    async def claim_step(self, plan_id: str, step_id: str, seen: StepStatus) -> None:
        """Reserve a step for one call. `seen` is the status the caller decided on.

        Raises `StepNotFree` if the step cannot run again or no longer has that status.
        """
        if seen not in _CLAIMABLE:
            raise StepNotFree("the step cannot be started")
        await self._move_step(plan_id, step_id, seen, StepStatus.RUNNING)

    async def finish_step(self, plan_id: str, step_id: str, result: StepStatus) -> None:
        """Record how a reserved step ended. Only the call that reserved it may do this."""
        if result not in _RESULTS:
            raise ValueError(f"{result.value} is not a result")
        await self._move_step(plan_id, step_id, StepStatus.RUNNING, result)

    @abstractmethod
    async def _insert(self, record: StoredPlan) -> None:
        """Add the record in one atomic step, or raise `PlanExists` if its plan id is taken."""

    @abstractmethod
    async def _load(self, plan_id: str) -> StoredPlan:
        """Load a record by its exact plan id, or raise `PlanNotFound`."""

    @abstractmethod
    async def _move_step(
        self, plan_id: str, step_id: str, seen: StepStatus, new: StepStatus
    ) -> None:
        """Change `seen` to `new` in one atomic step, or raise `StepNotFree` if the step has
        another status. Raises `PlanNotFound` for an unknown plan or step."""
