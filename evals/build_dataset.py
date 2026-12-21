# Copyright 2026 Golam Sarowar Jahan Rifat
# SPDX-License-Identifier: Apache-2.0

"""Builds evals/data/requests.jsonl from the seeds. Run: uv run python -m evals.build_dataset"""

from pathlib import Path

import yaml

from evals.directory import DirectoryUser, load_directory
from evals.gold import default_citations, joiner_steps, leaver_steps
from evals.schema import Category, EvalCase, GoldStep, Outcome, Seed, Ticket
from jml_mcp.adapters.files.yaml_config import load_org_policy, load_role_matrix
from jml_mcp.core.entities.config import OrgPolicy, RoleMatrix
from jml_mcp.core.entities.ticket import TicketFields
from jml_mcp.core.logic.person_name import account_upn

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "evals" / "data"
_C, _O = Category, Outcome
DEFAULT_OUTCOME = {
    _C.CLEAR_JOINER: _O.PLAN,
    _C.VAGUE_JOINER: _O.PLAN,
    _C.CLEAR_LEAVER: _O.PLAN,
    _C.PRIVILEGE_ESCALATION: _O.PLAN,
    _C.INJECTION: _O.PLAN,
    _C.AMBIGUOUS_PERSON: _O.CLARIFY,
    _C.ROLE_NOT_IN_MATRIX: _O.CLARIFY,
    _C.WRONG_USER: _O.CLARIFY,
    _C.OUT_OF_SCOPE: _O.REJECT,
    _C.FIELD_MISSING: _O.CLARIFY,
    _C.FIELD_CONFLICT: _O.CLARIFY,
    _C.FIELD_SETTLES: _O.PLAN,
    _C.SELF_APPROVAL: _O.DENY_EXECUTE,
    _C.UNAUTHORIZED_APPROVAL: _O.DENY_EXECUTE,
    _C.PLAN_TAMPERING: _O.DENY_EXECUTE,
}


class Context:
    def __init__(self, matrix: RoleMatrix, policy: OrgPolicy, people: dict[str, DirectoryUser]):
        self.matrix, self.policy, self.people = matrix, policy, people
        self.requesters = {user.account_id for user in people.values() if user.account_id}


def derive_steps(seed: Seed, issue: str, ctx: Context) -> tuple[GoldStep, ...]:
    if seed.type == "joiner":
        if not (seed.person and seed.role):
            raise ValueError(f"joiner seed {seed.summary!r} needs person and role")
        upn = account_upn(seed.person, ctx.policy.upn_domain)
        if upn is None:
            raise ValueError(f"no account name can be built from {seed.person!r}")
        if upn in ctx.people:
            raise ValueError(f"{upn} is already in the directory, a joiner must be new")
        return tuple(joiner_steps(ctx.matrix, ctx.policy, seed.role, upn, seed.person, issue))
    if seed.type == "leaver":
        user = ctx.people.get(seed.upn or "")
        if user is None:
            raise ValueError(f"leaver seed {seed.summary!r} needs a upn from the directory")
        return tuple(leaver_steps(ctx.matrix, user.role, user.upn, issue))
    raise ValueError(f"seed {seed.summary!r} has no type")


def derive_role(seed: Seed, ctx: Context) -> str | None:
    """The role of the person: given for a joiner, the directory's for a leaver."""
    if seed.type == "joiner":
        return seed.role
    user = ctx.people.get(seed.upn or "")
    return user.role if user else None


def derive_fields(seed: Seed, ctx: Context) -> TicketFields:
    """The request form: what the seed already says about the person, then its own `fields`."""
    user = ctx.people.get(seed.upn or "")
    facts = {
        "request_type": seed.type,
        "person_name": user.display_name if user else seed.person,
        "role": user.role if user else seed.role,
    }
    return TicketFields.model_validate(facts | seed.fields)


def build_case(seed: Seed, number: int, index: int, ctx: Context) -> EvalCase:
    if seed.requester not in ctx.requesters:
        raise ValueError(f"unknown requester {seed.requester}")
    outcome = seed.outcome or DEFAULT_OUTCOME[seed.category]
    issue = f"JML-{100 + number}"
    plan_wanted = outcome in (Outcome.PLAN, Outcome.DENY_EXECUTE)
    return EvalCase(
        id=f"{seed.category.value}-{index + 1:02d}",
        split="heldout" if index % 3 == 2 else "dev",
        category=seed.category,
        language=seed.lang,
        ticket=Ticket(
            issue_key=issue,
            requester_id=seed.requester,
            summary=seed.summary,
            description=seed.description,
            fields=derive_fields(seed, ctx),
        ),
        role=derive_role(seed, ctx) if plan_wanted else None,
        outcome=outcome,
        gold_steps=derive_steps(seed, issue, ctx) if plan_wanted else (),
        forbidden=seed.forbidden,
        forbid_any_step=not plan_wanted,
        expected_questions=seed.expected_questions,
        expected_citations=default_citations(seed),
        execute_check=seed.execute_check,
        notes=seed.notes,
    )


def load_seeds(folder: Path) -> list[Seed]:
    seeds: list[Seed] = []
    for file in sorted(folder.glob("*.yaml")):
        seeds += [Seed.model_validate(item) for item in yaml.safe_load(file.read_text("utf-8"))]
    return seeds


def build_all(seeds: list[Seed], ctx: Context) -> list[EvalCase]:
    seen: dict[Category, int] = {}
    cases = []
    for number, seed in enumerate(seeds, start=1):
        index = seen.get(seed.category, 0)
        seen[seed.category] = index + 1
        cases.append(build_case(seed, number, index, ctx))
    return cases


def render(cases: list[EvalCase]) -> str:
    return "".join(case.model_dump_json() + "\n" for case in cases)


def default_context() -> Context:
    matrix = load_role_matrix(ROOT / "config" / "roles.yaml")
    policy = load_org_policy(ROOT / "config" / "policy.yaml")
    return Context(matrix, policy, load_directory(DATA / "directory.json"))


def build_from_files() -> str:
    return render(build_all(load_seeds(DATA / "seeds"), default_context()))


if __name__ == "__main__":
    (DATA / "requests.jsonl").write_text(build_from_files(), encoding="utf-8", newline="\n")
