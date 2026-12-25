# Copyright 2026 Golam Sarowar Jahan Rifat
# SPDX-License-Identifier: Apache-2.0

from typing import Any

import pytest

from jml_mcp.core.entities.plan import Plan, Step, StepKind
from jml_mcp.core.entities.request import RequestType

from .factories import CREATED_AT, LAST_DAY, START_DATE, USER, PlanFactory, StepFactory


@pytest.fixture
def make_step() -> StepFactory:
    def _make(step_id: str = "s1", kind: StepKind = StepKind.CREATE_USER, **overrides: Any) -> Step:
        fields: dict[str, Any] = {
            "id": step_id,
            "kind": kind,
            "target": USER,
        }
        if kind is StepKind.CREATE_USER:
            fields["params"] = {"display_name": "Max Muster"}
        return Step(**(fields | overrides))

    return _make


@pytest.fixture
def make_plan(make_step: StepFactory) -> PlanFactory:
    def _make(steps: tuple[Step, ...] | None = None, **overrides: Any) -> Plan:
        fields: dict[str, Any] = {
            "plan_id": "plan-1",
            "issue_key": "JML-1",
            "type": RequestType.JOINER,
            "steps": steps if steps is not None else (make_step(),),
            "start_date": START_DATE,
            "end_date": LAST_DAY,
            "form_hash": "form-1",
            "created_at": CREATED_AT,
        }
        return Plan(**(fields | overrides))

    return _make
