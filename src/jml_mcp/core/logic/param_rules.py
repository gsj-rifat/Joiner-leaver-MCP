# Copyright 2026 Golam Sarowar Jahan Rifat
# SPDX-License-Identifier: Apache-2.0

from collections.abc import Callable

from jml_mcp.core.entities.plan import Step, StepKind
from jml_mcp.core.entities.policy import PolicySettings, Violation, ViolationCode
from jml_mcp.core.logic.person_name import is_readable_name
from jml_mcp.core.logic.step_kinds import PARAM_KEY

# Kinds whose value must be on a list the settings hold: (that list, code, message).
# Groups and the licence of an added role are checked elsewhere, against the role.
_ALLOWED: dict[StepKind, tuple[Callable[[PolicySettings], frozenset[str]], ViolationCode, str]] = {
    StepKind.REMOVE_LICENSE: (
        lambda s: s.licenses,
        ViolationCode.LICENSE_NOT_ALLOWED,
        "licence is not one the roles grant",
    ),
    StepKind.SET_USAGE_LOCATION: (
        lambda s: s.usage_locations,
        ViolationCode.LOCATION_NOT_ALLOWED,
        "usage location is not the company value",
    ),
    StepKind.CREATE_SUBTASK: (
        lambda s: s.subtask_topics,
        ViolationCode.TOPIC_NOT_ALLOWED,
        "sub-task topic is not a known one",
    ),
}


def shape_violations(step: Step) -> list[Violation]:
    """A step has exactly the one param its kind takes, or none. Missing or extra is invalid."""
    key = PARAM_KEY.get(step.kind)
    if set(step.params) == ({key} if key else set()):
        return []
    message = f"{step.kind.value} takes {key!r}" if key else f"{step.kind.value} takes no params"
    return [Violation(code=ViolationCode.INVALID_PARAMS, message=message, step_id=step.id)]


def value_violations(step: Step, settings: PolicySettings) -> list[Violation]:
    """The value of the param must be on its allowlist, or be a readable name.

    Call only on a step with a valid shape.
    """
    key = PARAM_KEY.get(step.kind)
    if step.kind is StepKind.CREATE_USER and not is_readable_name(step.params["display_name"]):
        message = "display name is not one line of plain readable text"
        return [Violation(code=ViolationCode.INVALID_PARAMS, message=message, step_id=step.id)]
    rule = _ALLOWED.get(step.kind)
    if rule is None or key is None:
        return []
    allowed, code, message = rule
    if step.params[key] in allowed(settings):
        return []
    return [Violation(code=code, message=message, step_id=step.id)]
