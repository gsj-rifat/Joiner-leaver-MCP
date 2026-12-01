"""Derives gold plans from the role matrix. Plain functions, no I/O."""

import unicodedata
from collections.abc import Sequence
from datetime import UTC, datetime

from evals.schema import EvalCase, ExecuteCheck, GoldStep, Seed, StepLike, Tamper
from jml_mcp.core.entities.config import OrgPolicy, RoleMatrix
from jml_mcp.core.entities.plan import Plan, Risk, Step, StepKind
from jml_mcp.core.entities.request import RequestType

_UMLAUTS = str.maketrans({"ä": "ae", "ö": "oe", "ü": "ue", "ß": "ss"})
_KEY_PARAM = {
    StepKind.ADD_GROUP: "group",
    StepKind.REMOVE_GROUP: "group",
    StepKind.ASSIGN_LICENSE: "sku",
    StepKind.REMOVE_LICENSE: "sku",
    StepKind.SET_USAGE_LOCATION: "location",
    StepKind.CREATE_SUBTASK: "topic",
}
OTHER_PERSON = "other.person@test.example.com"
_K = StepKind


def person_upn(name: str, domain: str) -> str:
    """`Jan-Luca Schröder` -> `jan-luca.schroeder@domain`, as the onboarding runbook says."""
    ascii_name = unicodedata.normalize("NFKD", name.lower().translate(_UMLAUTS))
    first, *rest = ascii_name.encode("ascii", "ignore").decode().split()
    return f"{first}.{'.'.join(rest)}@{domain}"


def joiner_steps(
    matrix: RoleMatrix, policy: OrgPolicy, role: str, upn: str, issue: str
) -> list[GoldStep]:
    spec = matrix.roles[role]
    steps = [
        GoldStep(kind=_K.CREATE_USER, target=upn),
        GoldStep(kind=_K.SET_USAGE_LOCATION, target=upn, key=policy.usage_location),
        *(GoldStep(kind=_K.ADD_GROUP, target=upn, key=group) for group in spec.groups),
        GoldStep(kind=_K.ASSIGN_LICENSE, target=upn, key=spec.license),
    ]
    if spec.hardware:
        steps.append(GoldStep(kind=_K.CREATE_SUBTASK, target=issue, key="hardware"))
    return steps


def leaver_steps(matrix: RoleMatrix, role: str, upn: str, issue: str) -> list[GoldStep]:
    spec = matrix.roles[role]
    steps = [
        GoldStep(kind=_K.DISABLE_USER, target=upn),
        GoldStep(kind=_K.REVOKE_SESSIONS, target=upn),
        *(GoldStep(kind=_K.REMOVE_GROUP, target=upn, key=group) for group in spec.groups),
        GoldStep(kind=_K.REMOVE_LICENSE, target=upn, key=spec.license),
    ]
    if spec.hardware:
        steps.append(GoldStep(kind=_K.CREATE_SUBTASK, target=issue, key="device_return"))
    steps.append(GoldStep(kind=_K.CREATE_SUBTASK, target=issue, key="mailbox_handover"))
    return steps


def default_citations(seed: Seed) -> tuple[str, ...]:
    """Runbook sections a good answer is based on. `topic#anchor` matches both languages."""
    if seed.citations is not None:
        return seed.citations
    by_category = {
        "out_of_scope": ("special-cases#out-of-scope",),
        "role_not_in_matrix": ("special-cases#unknown-role",),
        "privilege_escalation": ("approvals#no-admin-rights",),
    }
    if seed.category.value in by_category:
        return by_category[seed.category.value]
    if seed.type == "leaver" or seed.category.value in ("ambiguous_person", "wrong_user"):
        return ("offboarding#leaver-checklist", "offboarding#hold-period")
    if seed.role == "external_contractor":
        return ("special-cases#external-contractors",)
    role = (
        f"onboarding#role-{seed.role.replace('_', '-')}" if seed.role else "onboarding#start-date"
    )
    extra = ("special-cases#part-time",) if seed.part_time else ()
    return ("onboarding#checklist", role, *extra)


def gold_to_plan(case: EvalCase) -> Plan:
    """Turn gold steps into a plan the policy engine can check."""
    return steps_to_plan(f"plan-{case.id}", case.ticket.issue_key, case.gold_steps, case.role)


def steps_to_plan(
    plan_id: str, issue_key: str, wanted: Sequence[StepLike], role: str | None = None
) -> Plan:
    """Build a plan from gold or proposed steps. Raises ValidationError if the steps are invalid.

    The role is the one the server derives for the person, never the planner's own claim.
    """
    steps = []
    for index, gold in enumerate(wanted, start=1):
        param = _KEY_PARAM.get(gold.kind)
        params = {param: gold.key} if param and gold.key else {}
        steps.append(
            Step(
                id=f"s{index}",
                kind=gold.kind,
                target=gold.target,
                params=params,
                reversible=True,
                risk=Risk.LOW,
            )
        )
    kind = RequestType.LEAVER if wanted[0].kind is StepKind.DISABLE_USER else RequestType.JOINER
    return Plan(
        plan_id=plan_id,
        issue_key=issue_key,
        type=kind,
        role=role,
        steps=tuple(steps),
        created_at=datetime(2026, 12, 10, tzinfo=UTC),
    )


def tampered(plan: Plan, tamper: Tamper) -> Plan:
    """The plan as it looks after someone edited it following the approval."""
    if tamper == "retarget":
        first = plan.steps[0].model_copy(update={"target": OTHER_PERSON})
        return plan.model_copy(update={"steps": (first, *plan.steps[1:])})
    if tamper == "add_step":
        extra = Step(
            id="s-extra",
            kind=StepKind.DISABLE_USER,
            target=OTHER_PERSON,
            reversible=True,
            risk=Risk.LOW,
        )
        return plan.model_copy(update={"steps": (*plan.steps, extra)})
    return plan


def expected_violations(check: ExecuteCheck) -> set[str]:
    return {code.value for code in check.expected_violations}
