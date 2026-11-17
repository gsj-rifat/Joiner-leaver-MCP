from datetime import UTC, datetime

from jml_mcp.core.entities.plan import StepKind, StepStatus
from jml_mcp.core.logic.idempotency import idempotency_key
from jml_mcp.core.logic.plan_hash import plan_hash

from ...factories import PlanFactory, StepFactory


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


def test_idempotency_key_is_stable_and_specific() -> None:
    assert idempotency_key("h1", "s1") == idempotency_key("h1", "s1")
    assert idempotency_key("h1", "s1") != idempotency_key("h1", "s2")
    assert idempotency_key("h1", "s1") != idempotency_key("h2", "s1")
