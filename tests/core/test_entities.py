# Copyright 2026 Golam Sarowar Jahan Rifat
# SPDX-License-Identifier: Apache-2.0

from datetime import UTC, date, datetime

import pytest
from pydantic import ValidationError

from jml_mcp.core.entities.approval import ApprovalRecord
from jml_mcp.core.entities.audit import AuditEvent, AuditOutcome
from jml_mcp.core.entities.plan import StepKind, StepStatus
from jml_mcp.core.entities.request import Request, RequestType

from ..factories import PlanFactory, StepFactory


def test_step_defaults_to_pending(make_step: StepFactory) -> None:
    assert make_step().status is StepStatus.PENDING


def test_step_has_no_delete_user_kind() -> None:
    assert "delete_user" not in {kind.value for kind in StepKind}


def test_step_rejects_delete_user_kind(make_step: StepFactory) -> None:
    with pytest.raises(ValidationError):
        make_step(kind="delete_user")


def test_step_is_frozen(make_step: StepFactory) -> None:
    step = make_step()
    with pytest.raises(ValidationError):
        step.target = "other@test.example.com"  # type: ignore[misc]


def test_step_rejects_unknown_fields(make_step: StepFactory) -> None:
    with pytest.raises(ValidationError):
        make_step(is_admin=True)


@pytest.mark.parametrize("field", [{"reversible": True}, {"risk": "low"}])
def test_step_takes_no_reversibility_or_risk_from_the_planner(
    make_step: StepFactory, field: dict[str, object]
) -> None:
    """Both follow from the step kind in server code (`core/logic/step_kinds.py`)."""
    with pytest.raises(ValidationError):
        make_step(**field)


def test_step_rejects_empty_id(make_step: StepFactory) -> None:
    with pytest.raises(ValidationError):
        make_step(step_id="")


@pytest.mark.parametrize(
    ("plan_type", "field"), [(RequestType.JOINER, "start_date"), (RequestType.LEAVER, "end_date")]
)
def test_a_plan_cannot_exist_without_its_day(
    make_plan: PlanFactory, plan_type: RequestType, field: str
) -> None:
    with pytest.raises(ValidationError, match=field):
        make_plan(type=plan_type, **{field: None})


def test_a_plan_does_not_need_the_day_of_the_other_type(make_plan: PlanFactory) -> None:
    assert make_plan(type=RequestType.JOINER, end_date=None).end_date is None
    assert make_plan(type=RequestType.LEAVER, start_date=None).start_date is None


def test_plan_accepts_valid_dependencies(make_plan: PlanFactory, make_step: StepFactory) -> None:
    steps = (make_step("a"), make_step("b", depends_on=("a",)))
    assert make_plan(steps=steps).steps[1].depends_on == ("a",)


def test_plan_rejects_duplicate_step_ids(make_plan: PlanFactory, make_step: StepFactory) -> None:
    with pytest.raises(ValidationError, match="duplicate"):
        make_plan(steps=(make_step("a"), make_step("a")))


def test_plan_rejects_unknown_dependency(make_plan: PlanFactory, make_step: StepFactory) -> None:
    with pytest.raises(ValidationError, match="unknown"):
        make_plan(steps=(make_step("a", depends_on=("missing",)),))


def test_plan_rejects_self_dependency(make_plan: PlanFactory, make_step: StepFactory) -> None:
    with pytest.raises(ValidationError, match="itself"):
        make_plan(steps=(make_step("a", depends_on=("a",)),))


def test_plan_rejects_a_two_step_dependency_cycle(
    make_plan: PlanFactory, make_step: StepFactory
) -> None:
    steps = (make_step("a", depends_on=("b",)), make_step("b", depends_on=("a",)))
    with pytest.raises(ValidationError, match="cycle"):
        make_plan(steps=steps)


def test_plan_rejects_a_longer_dependency_cycle(
    make_plan: PlanFactory, make_step: StepFactory
) -> None:
    steps = (
        make_step("a", depends_on=("c",)),
        make_step("b", depends_on=("a",)),
        make_step("c", depends_on=("b",)),
    )
    with pytest.raises(ValidationError, match="cycle"):
        make_plan(steps=steps)


def test_plan_accepts_a_diamond_of_dependencies(
    make_plan: PlanFactory, make_step: StepFactory
) -> None:
    steps = (
        make_step("a"),
        make_step("b", depends_on=("a",)),
        make_step("c", depends_on=("a",)),
        make_step("d", depends_on=("b", "c")),
    )
    assert len(make_plan(steps=steps).steps) == 4


def test_step_params_cannot_be_changed_in_place(make_step: StepFactory) -> None:
    step = make_step(params={"group": "Sales"})
    with pytest.raises(TypeError):
        step.params["group"] = "Admins"  # type: ignore[index]
    assert step.params["group"] == "Sales"


def test_step_params_do_not_follow_the_dict_they_were_built_from(
    make_step: StepFactory,
) -> None:
    source = {"group": "Sales"}
    step = make_step(params=source)
    source["group"] = "Admins"
    assert step.params["group"] == "Sales"


def test_request_roundtrip() -> None:
    request = Request(
        issue_key="JML-7",
        type=RequestType.LEAVER,
        person_name="Max Muster",
        upn="max.muster@test.example.com",
        requester_id="acc-1",
        end_date=date(2026, 12, 31),
        raw_text="Max verlaesst die Firma.",
    )
    assert Request.model_validate(request.model_dump()) == request


def test_approval_record_holds_hash_and_time() -> None:
    record = ApprovalRecord(
        ticket_status="Approved",
        approver_id="acc-2",
        approved_plan_id="plan-1",
        approved_hash="abc",
        form_hash="def",
        approved_at=datetime(2026, 12, 10, 10, 0, tzinfo=UTC),
    )
    assert record.approved_hash == "abc"


def test_audit_event_outcomes_are_limited() -> None:
    assert {o.value for o in AuditOutcome} == {"allowed", "denied", "done", "error"}
    event = AuditEvent(
        event_id="e1",
        plan_id="plan-1",
        timestamp=datetime(2026, 12, 10, 10, 0, tzinfo=UTC),
        actor="agent",
        action="execute_step",
        outcome=AuditOutcome.DENIED,
        reason="NOT_APPROVED",
    )
    assert event.step_id is None
