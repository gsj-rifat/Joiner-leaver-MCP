# Copyright 2026 Golam Sarowar Jahan Rifat
# SPDX-License-Identifier: Apache-2.0

from collections.abc import Sequence

from jml_mcp.core.entities.config import Role
from jml_mcp.core.entities.plan import Step, StepKind
from jml_mcp.core.entities.subject import Joiner, Leaver, Removals
from jml_mcp.core.logic.step_kinds import PARAM_KEY

_K = StepKind


class _Steps:
    """Collects steps, numbers them and puts the value under the param name of the kind."""

    def __init__(self) -> None:
        self.steps: list[Step] = []

    def add(
        self, kind: StepKind, target: str, value: str | None = None, after: Sequence[str] = ()
    ) -> str:
        params = {PARAM_KEY[kind]: value} if value is not None else {}
        step_id = f"s{len(self.steps) + 1}"
        self.steps.append(
            Step(id=step_id, kind=kind, target=target, params=params, depends_on=tuple(after))
        )
        return step_id


def joiner_steps(joiner: Joiner, role: Role, location: str, issue_key: str) -> tuple[Step, ...]:
    """The onboarding checklist: the account first, then exactly what the role's row grants."""
    plan, upn = _Steps(), joiner.upn
    created = plan.add(_K.CREATE_USER, upn, joiner.display_name)
    located = plan.add(_K.SET_USAGE_LOCATION, upn, location, after=[created])
    for group in role.groups:
        plan.add(_K.ADD_GROUP, upn, group, after=[created])
    plan.add(_K.ASSIGN_LICENSE, upn, role.license, after=[located])
    if role.hardware:
        plan.add(_K.CREATE_SUBTASK, issue_key, "hardware")
    return tuple(plan.steps)


def leaver_steps(
    leaver: Leaver, removals: Removals, role: Role | None, issue_key: str
) -> tuple[Step, ...]:
    """The offboarding checklist: disable first, then take away what the account really holds.

    Devices are asked for unless the stated role is known to have none.
    """
    plan, upn = _Steps(), leaver.account.upn
    disabled = plan.add(_K.DISABLE_USER, upn)
    plan.add(_K.REVOKE_SESSIONS, upn, after=[disabled])
    for group in removals.groups:
        plan.add(_K.REMOVE_GROUP, upn, group, after=[disabled])
    for sku in removals.licenses:
        plan.add(_K.REMOVE_LICENSE, upn, sku, after=[disabled])
    if role is None or role.hardware:
        plan.add(_K.CREATE_SUBTASK, issue_key, "device_return")
    plan.add(_K.CREATE_SUBTASK, issue_key, "mailbox_handover")
    return tuple(plan.steps)
