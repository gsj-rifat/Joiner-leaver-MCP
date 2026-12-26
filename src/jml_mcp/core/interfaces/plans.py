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


def _new_record(plan: Plan) -> StoredPlan:
    # The hash leaves the status out, so a false `done` would go unnoticed later.
    if any(step.status is not StepStatus.PENDING for step in plan.steps):
        raise PlanNotNew("a new plan may only hold pending steps")
    return StoredPlan(plan=plan, plan_hash=plan_hash(plan))


class PlanStore(ABC):
    """Keeps every plan with its hash, so an approval can be held against what was planned.

    The base class computes the hash and checks each record it loads, so no implementation can
    skip either and no caller can supply a hash. It checks no policy: that is the engine's job.
    """

    async def save(self, plan: Plan) -> StoredPlan:
        """Store a new plan. Raises `PlanExists` or `PlanNotNew`."""
        record = _new_record(plan)
        await self._insert(record)
        return record

    async def save_or_reuse(self, plan: Plan) -> StoredPlan:
        """Store a new plan, or return the newest one of its ticket if that has the same content and
        nobody has started it.

        So a caller that lost the answer, or crashed, gets its plan back and not a second one. A
        plan that was replaced by another one never comes back.
        """
        record = _new_record(plan)
        plan_id = await self._insert_or_find(record)
        try:
            return await self.get(plan_id)
        except PlanCorrupted:
            if plan_id == plan.plan_id:
                raise
            return await self.save(plan)  # a damaged record must not block the ticket for good

    async def newest_id(self, issue_key: str) -> str | None:
        """The id of the plan stored last for this ticket, or None if it has no plan."""
        return await self._newest_id(issue_key)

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
    async def _insert_or_find(self, record: StoredPlan) -> str:
        """The id of the plan stored last for the same ticket, if it has this hash and all its steps
        are pending. Otherwise add the record as `_insert` does and return its id. All in one
        atomic step."""

    @abstractmethod
    async def _newest_id(self, issue_key: str) -> str | None:
        """The id of the plan stored last for exactly this ticket, whatever became of it."""

    @abstractmethod
    async def _load(self, plan_id: str) -> StoredPlan:
        """Load a record by its exact plan id, or raise `PlanNotFound`."""

    @abstractmethod
    async def _move_step(
        self, plan_id: str, step_id: str, seen: StepStatus, new: StepStatus
    ) -> None:
        """Change `seen` to `new` in one atomic step, or raise `StepNotFree` if the step has
        another status. Raises `PlanNotFound` for an unknown plan or step."""
