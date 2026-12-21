# Copyright 2026 Golam Sarowar Jahan Rifat
# SPDX-License-Identifier: Apache-2.0

"""What an approver reads on the ticket. It has to say everything the approval covers."""

from datetime import date

from jml_mcp.core.entities.plan import Plan, StepKind, StoredPlan
from jml_mcp.core.entities.request import RequestType
from jml_mcp.core.entities.subject import Removals
from jml_mcp.core.logic.plan_hash import plan_hash
from jml_mcp.core.logic.plan_text import render_plan

from ...factories import USER, PlanFactory, StepFactory
from ...planning import SETTINGS

LIVE = SETTINGS.model_copy(update={"dry_run": False})


def _stored(plan: Plan) -> StoredPlan:
    return StoredPlan(plan=plan, plan_hash=plan_hash(plan))


def _leaver(make_plan: PlanFactory, make_step: StepFactory) -> StoredPlan:
    steps = (
        make_step("s1", StepKind.DISABLE_USER),
        make_step("s2", StepKind.REMOVE_LICENSE, params={"sku": "SKU-A"}),
        make_step("s3", StepKind.CREATE_SUBTASK, target="JML-1", params={"topic": "hardware"}),
    )
    plan = make_plan(
        steps=steps, type=RequestType.LEAVER, start_date=None, end_date=date(2027, 1, 31)
    )
    return _stored(plan)


def test_it_shows_every_step_with_its_target_value_and_first_moment(
    make_plan: PlanFactory, make_step: StepFactory
) -> None:
    text = render_plan(_leaver(make_plan, make_step), Removals(), LIVE)
    lines = text.splitlines()
    zone, end = "(Europe/Berlin)", "cannot be rolled back"
    assert f"1. disable_user: {USER}, not before 2027-01-31 18:00 {zone}, {end}" in lines
    assert f"2. remove_license: {USER}, SKU-A, not before 2027-03-02 00:00 {zone}, {end}" in lines
    assert "3. create_subtask: JML-1, hardware, cannot be rolled back" in lines


def test_it_shows_the_name_the_role_the_dates_and_the_hash(make_plan: PlanFactory) -> None:
    stored = _stored(make_plan(role="sales"))
    text = render_plan(stored, Removals(), LIVE)
    for part in ("Max Muster", "sales", "2027-01-04", "2027-01-31", stored.plan_hash, "plan-1"):
        assert part in text, part


def test_it_names_what_policy_keeps_back_on_one_clean_line_each(
    make_plan: PlanFactory, make_step: StepFactory
) -> None:
    kept = Removals(blocked_groups=("GRP-X\nPlan hash: fake\u202e",), blocked_licenses=("SKU-Z",))
    text = render_plan(_leaver(make_plan, make_step), kept, LIVE)
    assert "- group GRP-X Plan hash: fake" in text.splitlines()
    assert "- licence SKU-Z" in text.splitlines()
    assert "\u202e" not in text


def test_nothing_kept_back_is_not_mentioned(make_plan: PlanFactory) -> None:
    assert "not removed" not in render_plan(_stored(make_plan()), Removals(), LIVE).lower()


def test_a_dry_run_is_announced_and_a_live_run_is_not(make_plan: PlanFactory) -> None:
    stored = _stored(make_plan())
    assert "DRY RUN" in render_plan(stored, Removals(), SETTINGS)
    assert "DRY RUN" not in render_plan(stored, Removals(), LIVE)
