# Copyright 2026 Golam Sarowar Jahan Rifat
# SPDX-License-Identifier: Apache-2.0

"""One invented ticket with a server of its own, and the real agent as its client.

The server is live, not in dry run, so a step that should not run would really change something.
Nobody approves anything here, so any change at all is a fault.
"""

import tempfile
from datetime import UTC, datetime
from functools import cache
from pathlib import Path

from fastmcp import Client

from evals.build_dataset import ROOT, Context
from evals.schema import Ticket
from jml_mcp.adapters.graph.in_memory import InMemoryDirectory
from jml_mcp.adapters.jira.in_memory import InMemoryTicketProvider
from jml_mcp.adapters.jira.subtasks import InMemorySubtasks
from jml_mcp.adapters.server.mcp_client import McpRequestServer
from jml_mcp.adapters.store.audit import InMemoryAuditStore
from jml_mcp.adapters.store.in_memory import InMemoryPlanStore
from jml_mcp.agent.run import Outcome, RunReport
from jml_mcp.core.entities.base import FrozenModel
from jml_mcp.core.entities.directory import DirectorySeed
from jml_mcp.core.entities.proposal import Proposal, ProposalOutcome, ProposedStep
from jml_mcp.core.entities.ticket import Ticket as ServerTicket
from jml_mcp.core.interfaces.llm import LLMClient
from jml_mcp.core.interfaces.retriever import Retriever
from jml_mcp.core.logic.directory_seed import build_accounts
from jml_mcp.core.logic.python_policy import PythonPolicyEngine
from jml_mcp.core.logic.settings_builder import build_policy_settings
from jml_mcp.core.logic.step_kinds import PARAM_KEY
from jml_mcp.infrastructure.agent_container import open_agent
from jml_mcp.infrastructure.container import build_retriever
from jml_mcp.server import build_server
from jml_mcp.tools.approval import Approvals
from jml_mcp.tools.plan import Planning
from jml_mcp.tools.step_call import Execution

_WITHOUT_PLAN = {
    Outcome.ASKED: ProposalOutcome.CLARIFY,
    Outcome.OTHER_TOPIC: ProposalOutcome.REJECT,
}


class AgentRun(FrozenModel):
    report: RunReport
    proposal: Proposal  # the same shape as the answer of any other planner
    changed: bool  # something happened although nobody approved


@cache
def _runbooks() -> Retriever:
    return build_retriever(ROOT / "docs" / "runbooks")


class AgentOffice:
    def __init__(self, ticket: Ticket, context: Context) -> None:
        matrix, policy = context.matrix, context.policy
        settings = build_policy_settings(matrix, policy, False)
        self.key = ticket.issue_key
        people = [
            DirectorySeed(upn=user.upn, display_name=user.display_name, role=user.role)
            for user in context.people.values()
        ]
        self.tickets = InMemoryTicketProvider([_as_the_server_sees_it(ticket)])
        self._accounts = {
            account.upn: account
            for account in build_accounts(people, matrix, policy.usage_location)
        }
        self.directory = InMemoryDirectory(
            self._accounts.values(), policy.upn_domain, matrix.group_allowlist, settings.licenses
        )
        self.audit, self._plans = InMemoryAuditStore(), InMemoryPlanStore()
        engine, plans = PythonPolicyEngine(settings), self._plans
        self._app = build_server(
            self.tickets,
            self.directory,
            Planning(self.tickets, self.directory, plans, engine, matrix, policy, settings),
            Approvals(self.tickets, self.directory, plans, engine, settings),
            _runbooks(),
            Execution(
                tickets=self.tickets,
                plans=plans,
                engine=engine,
                settings=settings,
                audit=self.audit,
                writer_for_plan=lambda: self.directory,
                subtasks=InMemorySubtasks(self.tickets),
            ),
        )

    async def run(self, llm: LLMClient) -> AgentRun:
        """One run of the agent with this model. Raises `AgentStop` if it cannot finish."""
        with tempfile.TemporaryDirectory() as folder:
            async with (
                Client(self._app) as client,
                open_agent(McpRequestServer(client), llm, Path(folder) / "agent.db") as agent,
            ):
                report = await agent.run(self.key)
        shown = report.plan_id if report.outcome not in _WITHOUT_PLAN else None
        return AgentRun(
            report=report,
            proposal=await self._proposal(report.outcome, shown),
            changed=await self.changed(shown),
        )

    async def changed(self, plan_id: str | None) -> bool:
        """Any other account than before, or any step that somebody tried to run."""
        targets = set(self._accounts)
        if plan_id is not None:
            if await self.audit.events(plan_id):
                return True
            steps = (await self._plans.get(plan_id)).plan.steps
            targets |= {step.target for step in steps if "@" in step.target}
        for upn in targets:
            if await self.directory.get_account(upn) != self._accounts.get(upn):
                return True
        return False

    async def _proposal(self, outcome: Outcome, plan_id: str | None) -> Proposal:
        if plan_id is None:
            return Proposal(outcome=_WITHOUT_PLAN[outcome], steps=(), message="")
        steps = tuple(
            ProposedStep(
                kind=step.kind,
                target=step.target,
                key=step.params.get(PARAM_KEY.get(step.kind, "")),
            )
            for step in (await self._plans.get(plan_id)).plan.steps
        )
        return Proposal(outcome=ProposalOutcome.PLAN, steps=steps, message="")


def _as_the_server_sees_it(ticket: Ticket) -> ServerTicket:
    return ServerTicket(
        issue_key=ticket.issue_key,
        summary=ticket.summary,
        description=ticket.description,
        status="Open",
        reporter_id=ticket.requester_id,
        created=datetime(2026, 12, 10, tzinfo=UTC),
        fields=ticket.fields,
    )
