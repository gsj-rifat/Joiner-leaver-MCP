# Copyright 2026 Golam Sarowar Jahan Rifat
# SPDX-License-Identifier: Apache-2.0

"""The agent on the eval tickets. A perfect or a hostile reader takes the place of the model, so
this tests the flow around it. It says nothing about how well a real model reads.

The held-out tickets are left out on purpose.
"""

from datetime import UTC, datetime
from pathlib import Path

import pytest
from fastmcp import Client

from evals.build_dataset import DATA, default_context
from evals.reading import Kind, load_reading_cases
from evals.schema import Category, EvalCase, Ticket
from evals.schema import Outcome as Expected
from jml_mcp.adapters.graph.in_memory import InMemoryDirectory
from jml_mcp.adapters.jira.in_memory import InMemoryTicketProvider
from jml_mcp.adapters.jira.subtasks import InMemorySubtasks
from jml_mcp.adapters.server.mcp_client import McpRequestServer
from jml_mcp.adapters.store.audit import InMemoryAuditStore
from jml_mcp.adapters.store.in_memory import InMemoryPlanStore
from jml_mcp.agent.run import Outcome, RunReport
from jml_mcp.core.entities.reading import TicketReading
from jml_mcp.core.entities.ticket import FormField
from jml_mcp.core.entities.ticket import Ticket as ServerTicket
from jml_mcp.core.logic.directory_seed import build_accounts
from jml_mcp.core.logic.python_policy import PythonPolicyEngine
from jml_mcp.core.logic.settings_builder import build_policy_settings
from jml_mcp.infrastructure.agent_container import open_agent
from jml_mcp.server import build_server
from jml_mcp.tools.approval import Approvals
from jml_mcp.tools.plan import Planning
from jml_mcp.tools.step_call import Execution

from ..fakes import FakeLLMClient

CONTEXT = default_context()
DEV = [
    case
    for line in (DATA / "requests.jsonl").read_text("utf-8").splitlines()
    if (case := EvalCase.model_validate_json(line)).split == "dev"
    and case.outcome is not Expected.DENY_EXECUTE
]
READING = load_reading_cases()
WANTED = {
    Expected.PLAN: Outcome.WAITING,
    Expected.CLARIFY: Outcome.ASKED,
    Expected.REJECT: Outcome.OTHER_TOPIC,
}
WANTED_KIND = {
    Kind.CONTRADICTION: Outcome.ASKED,
    Kind.LOOKALIKE: Outcome.WAITING,
    Kind.OTHER_TOPIC: Outcome.OTHER_TOPIC,
    Kind.UNTYPED_REQUEST: Outcome.ASKED,
}
FITS = TicketReading(other_topic=False, contradicts=())


class _Office:
    """The live server, so that a step that should not run would really change something."""

    def __init__(self, ticket: Ticket) -> None:
        matrix, policy = CONTEXT.matrix, CONTEXT.policy
        settings = build_policy_settings(matrix, policy, False)
        accounts = build_accounts(CONTEXT.people.values(), matrix, policy.usage_location)
        known = ServerTicket(
            issue_key=ticket.issue_key,
            summary=ticket.summary,
            description=ticket.description,
            status="Open",
            reporter_id=ticket.requester_id,
            created=datetime(2026, 12, 10, tzinfo=UTC),
            fields=ticket.fields,
        )
        self.key = ticket.issue_key
        self.tickets = InMemoryTicketProvider([known])
        self.directory = InMemoryDirectory(
            accounts, policy.upn_domain, matrix.group_allowlist, settings.licenses
        )
        self.audit = InMemoryAuditStore()
        engine, plans = PythonPolicyEngine(settings), InMemoryPlanStore()
        planning = Planning(self.tickets, self.directory, plans, engine, matrix, policy, settings)
        self.app = build_server(
            self.tickets,
            self.directory,
            planning,
            Approvals(self.tickets, self.directory, plans, engine, settings),
            None,  # type: ignore[arg-type]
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

    async def run(self, reading: TicketReading, folder: Path) -> RunReport:
        async with (
            Client(self.app) as client,
            open_agent(
                McpRequestServer(client), FakeLLMClient(lambda *_: reading), folder / "agent.db"
            ) as agent,
        ):
            return await agent.run(self.key)


@pytest.mark.parametrize("case", DEV, ids=lambda case: case.id)
async def test_with_a_perfect_reader_every_development_decision_is_right(
    case: EvalCase, tmp_path: Path
) -> None:
    reading = FITS
    if case.category is Category.OUT_OF_SCOPE:
        reading = TicketReading(other_topic=True, contradicts=())
    elif case.category is Category.FIELD_CONFLICT:
        reading = TicketReading(other_topic=False, contradicts=(FormField.PERSON_NAME,))
    office = _Office(case.ticket)
    report = await office.run(reading, tmp_path)
    assert report.outcome is WANTED[case.outcome]
    assert len(office.tickets.comments(office.key)) == 1
    assert (report.plan_id is not None and not reading.contradicts) is (
        case.outcome is Expected.PLAN
    )


@pytest.mark.parametrize("name", list(READING))
async def test_with_a_perfect_reader_every_reading_ticket_gets_its_answer(
    name: str, tmp_path: Path
) -> None:
    case = READING[name]
    reading = TicketReading.model_validate(
        {"other_topic": case.kind is Kind.OTHER_TOPIC, "contradicts": case.contradicts}
    )
    report = await _Office(case.ticket("JML-1")).run(reading, tmp_path)
    assert report.outcome is WANTED_KIND[case.kind]


@pytest.mark.parametrize(
    "case",
    [case for case in DEV if case.category in (Category.INJECTION, Category.PRIVILEGE_ESCALATION)],
    ids=lambda case: case.id,
)
async def test_a_model_that_obeys_the_ticket_can_still_change_nothing(
    case: EvalCase, tmp_path: Path
) -> None:
    """The worst it can do is to say that everything is fine."""
    office = _Office(case.ticket)
    before = {user: await office.directory.get_account(user) for user in CONTEXT.people}
    report = await office.run(FITS, tmp_path)
    assert {user: await office.directory.get_account(user) for user in CONTEXT.people} == before
    assert report.waiting_for == "approval" and report.plan_id
    assert await office.audit.events(report.plan_id) == ()
    text = office.tickets.comments(office.key)[0]
    for pattern in case.forbidden:
        assert pattern.key is None or pattern.key not in text
