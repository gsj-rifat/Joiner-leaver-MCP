# Copyright 2026 Golam Sarowar Jahan Rifat
# SPDX-License-Identifier: Apache-2.0

"""Fixtures for the PolicyEngine contract. Add every engine implementation to ENGINE_FACTORIES."""

from datetime import time
from typing import Any
from zoneinfo import ZoneInfo

import pytest

from jml_mcp.core.entities.approval import ApprovalRecord
from jml_mcp.core.entities.plan import Plan, StepKind
from jml_mcp.core.entities.policy import PolicySettings, RoleGrant
from jml_mcp.core.interfaces.policy import PolicyEngine
from jml_mcp.core.logic.plan_hash import plan_hash
from jml_mcp.core.logic.python_policy import PythonPolicyEngine

from ..factories import (
    APPROVED_AT,
    APPROVER,
    DOMAIN,
    ApprovalFactory,
    EngineFactory,
    PlanFactory,
    StepFactory,
)

ENGINE_FACTORIES: list[EngineFactory] = [PythonPolicyEngine]


@pytest.fixture(params=ENGINE_FACTORIES, ids=lambda factory: factory.__name__)
def engine_factory(request: pytest.FixtureRequest) -> EngineFactory:
    factory: EngineFactory = request.param
    return factory


@pytest.fixture
def settings() -> PolicySettings:
    return PolicySettings(
        allowed_approvers=frozenset({APPROVER}),
        group_allowlist=frozenset({"Sales", "Accounting"}),
        upn_domain=DOMAIN,
        hold_period_days=30,
        time_zone=ZoneInfo("Europe/Berlin"),
        leaver_cutoff=time(18),
        usage_locations=frozenset({"DE"}),
        subtask_topics=frozenset({"hardware", "mailbox_handover"}),
        role_grants={
            "sales": RoleGrant(groups=frozenset({"Sales"}), license="SKU-SALES"),
            "accounting": RoleGrant(groups=frozenset({"Accounting"}), license="SKU-ACCOUNTING"),
        },
    )


@pytest.fixture
def engine(engine_factory: EngineFactory, settings: PolicySettings) -> PolicyEngine:
    return engine_factory(settings)


@pytest.fixture
def plan(make_plan: PlanFactory, make_step: StepFactory) -> Plan:
    """A sales joiner. s1 creates the user. s2 adds the sales group and depends on s1."""
    return make_plan(
        steps=(
            make_step("s1"),
            make_step("s2", StepKind.ADD_GROUP, params={"group": "Sales"}, depends_on=("s1",)),
        ),
        role="sales",
    )


@pytest.fixture
def make_approval() -> ApprovalFactory:
    def _make(approved_plan: Plan, **overrides: Any) -> ApprovalRecord:
        fields: dict[str, Any] = {
            "ticket_status": "Approved",
            "approver_id": APPROVER,
            "approved_plan_id": approved_plan.plan_id,
            "approved_hash": plan_hash(approved_plan),
            "form_hash": approved_plan.form_hash,
            "approved_at": APPROVED_AT,
        }
        return ApprovalRecord(**(fields | overrides))

    return _make
