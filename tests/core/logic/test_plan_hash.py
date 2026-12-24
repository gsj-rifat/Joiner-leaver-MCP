# Copyright 2026 Golam Sarowar Jahan Rifat
# SPDX-License-Identifier: Apache-2.0

import hashlib
from datetime import UTC, date, datetime

import pytest
from pydantic import ValidationError

from jml_mcp.core.entities.plan import Plan, StepKind, StepStatus
from jml_mcp.core.logic.idempotency import idempotency_key
from jml_mcp.core.logic.plan_hash import plan_hash

from ...factories import CREATED_AT, PlanFactory, StepFactory


def test_hash_is_deterministic_sha256_hex(make_plan: PlanFactory) -> None:
    first, second = plan_hash(make_plan()), plan_hash(make_plan())
    assert first == second
    assert len(first) == 64
    assert int(first, 16) >= 0


def test_changed_target_changes_hash(make_plan: PlanFactory, make_step: StepFactory) -> None:
    original = plan_hash(make_plan())
    edited = plan_hash(make_plan(steps=(make_step(target="other@test.example.com"),)))
    assert original != edited


def test_added_step_changes_hash(make_plan: PlanFactory, make_step: StepFactory) -> None:
    original = plan_hash(make_plan())
    extended = plan_hash(make_plan(steps=(make_step("s1"), make_step("s2", StepKind.ADD_GROUP))))
    assert original != extended


def test_step_order_changes_hash(make_plan: PlanFactory, make_step: StepFactory) -> None:
    a, b = make_step("a"), make_step("b", StepKind.DISABLE_USER)
    assert plan_hash(make_plan(steps=(a, b))) != plan_hash(make_plan(steps=(b, a)))


def test_params_change_changes_hash(make_plan: PlanFactory, make_step: StepFactory) -> None:
    sales = plan_hash(
        make_plan(steps=(make_step(kind=StepKind.ADD_GROUP, params={"group": "Sales"}),))
    )
    admin = plan_hash(
        make_plan(steps=(make_step(kind=StepKind.ADD_GROUP, params={"group": "Admins"}),))
    )
    assert sales != admin


def test_params_key_order_does_not_change_hash(
    make_plan: PlanFactory, make_step: StepFactory
) -> None:
    one = make_step(params={"a": "1", "b": "2"})
    two = make_step(params={"b": "2", "a": "1"})
    assert plan_hash(make_plan(steps=(one,))) == plan_hash(make_plan(steps=(two,)))


def test_step_status_does_not_change_hash(make_plan: PlanFactory, make_step: StepFactory) -> None:
    pending = make_plan(steps=(make_step(),))
    done = make_plan(steps=(make_step(status=StepStatus.DONE),))
    assert plan_hash(pending) == plan_hash(done)


def test_plan_id_and_creation_time_do_not_change_hash(make_plan: PlanFactory) -> None:
    other = make_plan(plan_id="plan-2", created_at=datetime(2027, 1, 1, tzinfo=UTC))
    assert plan_hash(make_plan()) == plan_hash(other)


def test_issue_key_changes_hash(make_plan: PlanFactory) -> None:
    assert plan_hash(make_plan()) != plan_hash(make_plan(issue_key="JML-2"))


def test_role_changes_hash(make_plan: PlanFactory) -> None:
    accounting = plan_hash(make_plan(role="accounting"))
    assert accounting != plan_hash(make_plan(role="sales"))
    assert accounting != plan_hash(make_plan())


@pytest.mark.parametrize("field", ["start_date", "end_date"])
def test_dates_change_the_hash(make_plan: PlanFactory, field: str) -> None:
    """The approver approves the day too, so nobody can bring it forward afterwards."""
    moved = make_plan(**{field: date(2026, 12, 24)})
    assert plan_hash(moved) != plan_hash(make_plan())


def test_another_request_form_is_another_plan(make_plan: PlanFactory) -> None:
    assert plan_hash(make_plan(form_hash="form-2")) != plan_hash(make_plan())


def test_a_plan_has_no_role_unless_one_is_given(make_plan: PlanFactory) -> None:
    assert make_plan().role is None
    assert make_plan(role="sales").role == "sales"


def test_an_empty_role_is_rejected(make_plan: PlanFactory) -> None:
    with pytest.raises(ValidationError):
        make_plan(role="")


def test_golden_vector_pins_the_algorithm() -> None:
    """Any other implementation (the Rust engine) must produce this exact hash.

    Canonical form: JSON with sorted keys, no whitespace, UTF-8 (no \\u escapes), step status,
    plan id and creation time left out. The role is part of it (ADR-006, amended when the role
    check was added). Steps carry no reversibility or risk: server code derives those from the
    kind (ADR-006, second amendment). Dates are ISO text, `null` when there is none (ADR-015).
    The hash of the request form is part of it (ADR-022).
    Do not change the expected value without an ADR.
    """
    plan = Plan.model_validate(
        {
            "plan_id": "p-golden",
            "issue_key": "JML-42",
            "type": "joiner",
            "role": "accounting",
            "start_date": "2027-02-01",
            "form_hash": "f0",
            "created_at": CREATED_AT,
            "steps": [
                {
                    "id": "s1",
                    "kind": "create_user",
                    "target": "anna.beispiel@test.example.com",
                },
                {
                    "id": "s2",
                    "kind": "add_group",
                    "target": "anna.beispiel@test.example.com",
                    "params": {"group": "Accounting", "note": "Büro"},
                    "depends_on": ["s1"],
                    "status": "done",
                },
            ],
        }
    )
    canonical = (
        '{"end_date":null,"form_hash":"f0","issue_key":"JML-42","role":"accounting",'
        '"start_date":"2027-02-01",'
        '"steps":['
        '{"depends_on":[],"id":"s1","kind":"create_user","params":{},'
        '"target":"anna.beispiel@test.example.com"},'
        '{"depends_on":["s1"],"id":"s2","kind":"add_group",'
        '"params":{"group":"Accounting","note":"Büro"},'
        '"target":"anna.beispiel@test.example.com"}],"type":"joiner"}'
    )
    expected = "3683ba6688c07e918fe3ba000f383432e755e22ebf2331cb45993316af4705f7"
    assert hashlib.sha256(canonical.encode("utf-8")).hexdigest() == expected
    assert plan_hash(plan) == expected


def test_another_display_name_is_another_plan(
    make_plan: PlanFactory, make_step: StepFactory
) -> None:
    """The approver sees the name, so nobody can change it after the approval."""
    renamed = make_step(params={"display_name": "Max Mustermann"})
    assert plan_hash(make_plan()) != plan_hash(make_plan(steps=(renamed,)))


def test_idempotency_key_is_stable_and_specific() -> None:
    assert idempotency_key("h1", "s1") == idempotency_key("h1", "s1")
    assert idempotency_key("h1", "s1") != idempotency_key("h1", "s2")
    assert idempotency_key("h1", "s1") != idempotency_key("h2", "s1")
