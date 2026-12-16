from abc import ABC, abstractmethod
from datetime import date

from jml_mcp.core.entities.approval import ApprovalRecord
from jml_mcp.core.entities.plan import Plan
from jml_mcp.core.entities.policy import PolicyDecision, Violation


class PolicyEngine(ABC):
    """Safety rules for plans and step execution.

    Synchronous on purpose: pure computation, no I/O. Every implementation (Python now, Rust later)
    must pass the contract tests in tests/contract.
    """

    @abstractmethod
    def validate_plan(self, plan: Plan) -> tuple[Violation, ...]:
        """Static checks on a plan before it is shown for approval."""

    @abstractmethod
    def check_execute(
        self,
        plan: Plan,
        step_id: str,
        approval: ApprovalRecord,
        requester_id: str,
        today: date,
    ) -> PolicyDecision:
        """Decide whether one step may run now. Evaluates every rule and reports all violations.

        `today` is the date where the company is, from the server's clock and never from a caller.
        """
