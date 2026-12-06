"""A plan step becomes exactly one directory call. The policy engine checks policy, not this."""

from typing import Any

import pytest

from jml_mcp.core.entities.plan import StepKind
from jml_mcp.core.logic.step_dispatch import BadStep, apply_step
from jml_mcp.core.logic.step_kinds import PARAM_KEY

from ...directory_spy import SpyDirectory
from ...factories import USER, StepFactory

CASES = [
    (StepKind.SET_USAGE_LOCATION, {"location": "DE"}, ("set_usage_location", USER, "DE")),
    (StepKind.ADD_GROUP, {"group": "GRP-A"}, ("add_group", USER, "GRP-A")),
    (StepKind.REMOVE_GROUP, {"group": "GRP-A"}, ("remove_group", USER, "GRP-A")),
    (StepKind.ASSIGN_LICENSE, {"sku": "SKU-A"}, ("assign_license", USER, "SKU-A")),
    (StepKind.REMOVE_LICENSE, {"sku": "SKU-A"}, ("remove_license", USER, "SKU-A")),
    (StepKind.DISABLE_USER, {}, ("disable_user", USER)),
    (StepKind.REVOKE_SESSIONS, {}, ("revoke_sessions", USER)),
]


@pytest.mark.parametrize(("kind", "params", "expected"), CASES, ids=lambda case: str(case)[:30])
async def test_each_kind_makes_the_one_matching_call(
    make_step: StepFactory, kind: StepKind, params: dict[str, str], expected: tuple[str, ...]
) -> None:
    spy = SpyDirectory()
    result = await apply_step(spy, make_step("s1", kind, params=params))
    assert spy.calls == [expected]
    assert result.detail == "spy"


async def test_create_user_uses_the_display_name_it_is_given(make_step: StepFactory) -> None:
    spy = SpyDirectory()
    await apply_step(spy, make_step("s1", StepKind.CREATE_USER), display_name="Max Muster")
    assert spy.calls == [("create_user", USER, "Max Muster")]


async def test_create_user_without_a_display_name_is_refused(make_step: StepFactory) -> None:
    spy = SpyDirectory()
    with pytest.raises(BadStep):
        await apply_step(spy, make_step("s1", StepKind.CREATE_USER))
    assert spy.calls == []


async def test_a_sub_task_is_not_a_directory_step(make_step: StepFactory) -> None:
    spy = SpyDirectory()
    step = make_step("s1", StepKind.CREATE_SUBTASK, target="JML-1", params={"topic": "hardware"})
    with pytest.raises(BadStep):
        await apply_step(spy, step)
    assert spy.calls == []


@pytest.mark.parametrize(
    "kind", [kind for kind in PARAM_KEY if kind is not StepKind.CREATE_SUBTASK]
)
async def test_a_step_without_its_param_is_refused(make_step: StepFactory, kind: StepKind) -> None:
    spy = SpyDirectory()
    with pytest.raises(BadStep):
        await apply_step(spy, make_step("s1", kind))
    assert spy.calls == []


async def test_every_kind_is_handled_so_a_new_kind_cannot_be_forgotten(
    make_step: StepFactory,
) -> None:
    for kind in StepKind:
        if kind is StepKind.CREATE_SUBTASK:
            continue
        key = PARAM_KEY.get(kind)
        params: dict[str, Any] = {key: "x"} if key else {}
        spy = SpyDirectory()
        await apply_step(spy, make_step("s1", kind, params=params), display_name="Max Muster")
        assert len(spy.calls) == 1, kind
