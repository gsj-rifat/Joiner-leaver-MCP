from jml_mcp.core.entities.plan import StoredPlan
from jml_mcp.core.interfaces.plans import PlanExists, PlanNotFound, PlanStore


class InMemoryPlanStore(PlanStore):
    """Keeps plans in memory for tests, demos and local runs. A restart loses all of them."""

    def __init__(self) -> None:
        self._records: dict[str, StoredPlan] = {}

    async def _insert(self, record: StoredPlan) -> None:
        # Nothing is awaited between the check and the write, so two saves cannot both pass.
        if record.plan.plan_id in self._records:
            raise PlanExists("a plan with this id is already stored")
        self._records[record.plan.plan_id] = record

    async def _load(self, plan_id: str) -> StoredPlan:
        try:
            return self._records[plan_id]
        except KeyError:
            raise PlanNotFound("no such plan") from None
