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


class PlanCorrupted(PlanStoreError):
    """The stored record is not the plan that was saved."""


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

    @abstractmethod
    async def _insert(self, record: StoredPlan) -> None:
        """Add the record in one atomic step, or raise `PlanExists` if its plan id is taken."""

    @abstractmethod
    async def _load(self, plan_id: str) -> StoredPlan:
        """Load a record by its exact plan id, or raise `PlanNotFound`."""
