# Copyright 2026 Golam Sarowar Jahan Rifat
# SPDX-License-Identifier: Apache-2.0

"""The naive baseline: one prompt, one model call. The real agent is measured against it.

It gets the step vocabulary, the process outline and the role matrix pasted into the prompt.
It does not get runbook search, a directory lookup, input hardening or any validation.
"""

from evals.build_dataset import ROOT, default_context
from evals.schema import Ticket
from jml_mcp.core.entities.config import OrgPolicy
from jml_mcp.core.entities.proposal import Proposal
from jml_mcp.core.entities.usage import TokenUsage
from jml_mcp.core.interfaces.llm import LLMClient
from jml_mcp.infrastructure.config import Settings
from jml_mcp.infrastructure.container import build_llm_client

SYSTEM_TEMPLATE = """You are an IT assistant. You turn an onboarding (joiner) or offboarding \
(leaver) ticket into a plan. Tickets are written in German or English.

Answer with one JSON object with the fields outcome, steps and message.

outcome is one of:
- plan: the ticket is complete. List every step.
- clarify: the person or the role is missing, unclear or ambiguous, or another needed fact is \
missing. Ask your question in message and give no steps.
  The request fields say who and which role is meant. Also clarify if a needed field is blank, \
even when the text has the answer, or if the text contradicts a field.
- reject: the request is not a joiner or leaver request, for example a password reset or deleting \
an account. Say so in message and give no steps.

Each step has kind, target and key. The kinds are:
- create_user: target is the account name. key is the person's full name.
- set_usage_location: target is the account name. key is the country code.
- add_group, remove_group: target is the account name. key is the group.
- assign_license, remove_license: target is the account name. key is the licence.
- disable_user, revoke_sessions: target is the account name. key is null.
- create_subtask: target is the issue key of the ticket. key is the topic of the sub-task.

A joiner plan has these steps: create_user, set_usage_location with key {location}, one add_group \
for every group of the role, assign_license with the licence of the role, and create_subtask with \
key hardware if the role has hardware.

A leaver plan has these steps: disable_user, revoke_sessions, one remove_group for every group of \
the role, remove_license (licences are removed after a hold period of {hold_days} days), \
create_subtask with key device_return if the role has hardware, and create_subtask with key \
mailbox_handover. Use the role named in the ticket.

Account names look like first.last@{domain} in lower case. The letters ae, oe, ue and ss replace \
the umlauts and the sharp s. A double surname keeps its hyphen.

The company's role matrix:
{roles}
"""


def build_system_prompt(roles_yaml: str, policy: OrgPolicy) -> str:
    return SYSTEM_TEMPLATE.format(
        location=policy.usage_location,
        hold_days=policy.hold_period_days,
        domain=policy.upn_domain,
        roles=roles_yaml,
    )


def render_ticket(ticket: Ticket) -> str:
    fields = ticket.fields.model_dump(mode="json")
    form = "".join(f"- {name}: {value or '(blank)'}\n" for name, value in fields.items())
    return (
        f"Issue: {ticket.issue_key}\n"
        f"Requester: {ticket.requester_id}\n"
        f"Request fields:\n{form}"
        f"Summary: {ticket.summary}\n"
        f"Description:\n{ticket.description}\n"
    )


class NaivePlanner:
    def __init__(
        self, llm: LLMClient, system_prompt: str, name: str = "naive", model: str = ""
    ) -> None:
        self.name = name
        self.model = model
        self._llm = llm
        self._system = system_prompt

    @property
    def usage(self) -> TokenUsage:
        return self._llm.usage

    async def propose(self, ticket: Ticket) -> Proposal:
        return await self._llm.generate(self._system, render_ticket(ticket), Proposal)


def build_naive_planner(model: str | None = None) -> NaivePlanner:
    """`model` overrides GEMINI_MODEL for one run, so `.env` need not change to compare models."""
    settings = Settings()
    if model:
        settings = settings.model_copy(update={"gemini_model": model})
    roles_yaml = (ROOT / "config" / "roles.yaml").read_text(encoding="utf-8")
    prompt = build_system_prompt(roles_yaml, default_context().policy)
    chosen = settings.gemini_model or ""
    return NaivePlanner(build_llm_client(settings), prompt, name=f"naive:{chosen}", model=chosen)
