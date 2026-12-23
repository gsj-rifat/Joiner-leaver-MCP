# Copyright 2026 Golam Sarowar Jahan Rifat
# SPDX-License-Identifier: Apache-2.0

"""The only place where concrete classes are chosen and wired together."""

from pathlib import Path

from fastmcp import FastMCP

from jml_mcp.adapters.files.runbooks import load_runbooks
from jml_mcp.adapters.files.yaml_config import (
    load_directory_seed,
    load_org_policy,
    load_role_matrix,
    load_tickets,
)
from jml_mcp.adapters.graph.dry_run import DryRunDirectory
from jml_mcp.adapters.graph.in_memory import InMemoryDirectory
from jml_mcp.adapters.jira.in_memory import InMemoryTicketProvider
from jml_mcp.adapters.jira.subtasks import DryRunSubtasks, InMemorySubtasks
from jml_mcp.adapters.llm.gemini import GeminiClient
from jml_mcp.adapters.store.audit import InMemoryAuditStore
from jml_mcp.adapters.store.in_memory import InMemoryPlanStore
from jml_mcp.adapters.store.sqlite import open_stores
from jml_mcp.core.interfaces.audit import AuditStore
from jml_mcp.core.interfaces.directory import Directory, DirectoryReader
from jml_mcp.core.interfaces.llm import LLMClient
from jml_mcp.core.interfaces.plans import PlanStore
from jml_mcp.core.interfaces.retriever import Retriever
from jml_mcp.core.interfaces.tickets import TicketProvider, TicketSystem
from jml_mcp.core.logic.directory_seed import build_accounts
from jml_mcp.core.logic.python_policy import PythonPolicyEngine
from jml_mcp.core.logic.settings_builder import ConfigError, build_policy_settings
from jml_mcp.infrastructure.config import Settings
from jml_mcp.retrieval.keyword_search import KeywordRetriever
from jml_mcp.server import build_server
from jml_mcp.tools.approval import Approvals
from jml_mcp.tools.plan import Planning
from jml_mcp.tools.step_call import Execution


def build_llm_client(settings: Settings) -> LLMClient:
    if settings.gemini_api_key is None or not settings.gemini_model:
        raise ConfigError("set GEMINI_API_KEY and GEMINI_MODEL in .env to use the LLM")
    return GeminiClient(
        model=settings.gemini_model,
        api_key=settings.gemini_api_key.get_secret_value(),
        timeout_seconds=settings.llm_timeout_seconds,
    )


def build_ticket_provider(settings: Settings) -> TicketSystem:
    return InMemoryTicketProvider(load_tickets(settings.config_dir / "demo_tickets.yaml"))


def build_directory(settings: Settings) -> Directory:
    """The fake tenant. With DRY_RUN each step gets a new wrapper that holds only a reader, so
    nothing can be written. Without it the writer is the fake itself."""
    matrix = load_role_matrix(settings.config_dir / "roles.yaml")
    policy = load_org_policy(settings.config_dir / "policy.yaml")
    seeds = load_directory_seed(settings.config_dir / "demo_directory.yaml")
    tenant = InMemoryDirectory(
        build_accounts(seeds, matrix, policy.usage_location),
        policy.upn_domain,
        groups=matrix.group_allowlist | set(policy.never_assignable),
        licenses={role.license for role in matrix.roles.values()},
    )
    if settings.dry_run:
        domain = policy.upn_domain
        return Directory(reader=tenant, writer_for_plan=lambda: DryRunDirectory(tenant, domain))
    return Directory(reader=tenant, writer_for_plan=lambda: tenant)


def build_stores(settings: Settings) -> tuple[PlanStore, AuditStore]:
    """In memory unless DATABASE_PATH names a file. Then both share it, and no second server can."""
    if settings.database_path is None:
        return InMemoryPlanStore(), InMemoryAuditStore()
    stores = open_stores(settings.database_path)
    return stores.plans, stores.audit


def build_planning(
    settings: Settings, tickets: TicketProvider, directory: DirectoryReader, plans: PlanStore
) -> Planning:
    """The plan tools get a reader and never a writer. An unsafe configuration fails here."""
    matrix = load_role_matrix(settings.config_dir / "roles.yaml")
    policy = load_org_policy(settings.config_dir / "policy.yaml")
    policy_settings = build_policy_settings(matrix, policy, settings.dry_run)
    return Planning(
        tickets=tickets,
        directory=directory,
        plans=plans,
        engine=PythonPolicyEngine(policy_settings),
        matrix=matrix,
        policy=policy,
        settings=policy_settings,
    )


def build_approvals(tickets: TicketSystem, planning: Planning) -> Approvals:
    """One store and one engine for all tools, so an approval is held against the stored plan."""
    return Approvals(
        tickets=tickets,
        directory=planning.directory,
        plans=planning.plans,
        engine=planning.engine,
        settings=planning.settings,
    )


def build_execution(
    settings: Settings,
    tickets: TicketSystem,
    directory: Directory,
    planning: Planning,
    audit: AuditStore,
) -> Execution:
    """The only part that gets writers. With DRY_RUN neither of the two can write."""
    subtasks = InMemorySubtasks(tickets)
    return Execution(
        tickets=tickets,
        plans=planning.plans,
        engine=planning.engine,
        settings=planning.settings,
        audit=audit,
        writer_for_plan=directory.writer_for_plan,
        subtasks=DryRunSubtasks(subtasks) if settings.dry_run else subtasks,
    )


def build_retriever(folder: Path) -> Retriever:
    """Only the read tool gets it. Planning and approvals never see runbook text."""
    return KeywordRetriever(load_runbooks(folder))


def build_app(settings: Settings) -> FastMCP:
    tickets, directory = build_ticket_provider(settings), build_directory(settings)
    plans, audit = build_stores(settings)
    planning = build_planning(settings, tickets, directory.reader, plans)
    return build_server(
        tickets,
        directory.reader,
        planning,
        build_approvals(tickets, planning),
        build_retriever(settings.runbook_dir),
        build_execution(settings, tickets, directory, planning, audit),
    )
