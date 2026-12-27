# Copyright 2026 Golam Sarowar Jahan Rifat
# SPDX-License-Identifier: Apache-2.0

"""The tickets for the model's reading check are fair: only the text can give the answer."""

import hashlib
import re
from collections import Counter
from datetime import UTC, datetime

import pytest
from pydantic import ValidationError

from evals.build_dataset import DATA, default_context
from evals.reading import READING_CASES, Kind, ReadingCase, load_reading_cases
from evals.schema import EvalCase
from jml_mcp.adapters.graph.in_memory import InMemoryDirectory
from jml_mcp.adapters.jira.in_memory import InMemoryTicketProvider
from jml_mcp.adapters.store.in_memory import InMemoryPlanStore
from jml_mcp.core.entities.draft import PlanAnswer
from jml_mcp.core.entities.request import RequestType
from jml_mcp.core.entities.subject import QuestionCode
from jml_mcp.core.entities.ticket import Ticket, TicketFields
from jml_mcp.core.logic.directory_seed import build_accounts
from jml_mcp.core.logic.person_name import account_upn
from jml_mcp.core.logic.python_policy import PythonPolicyEngine
from jml_mcp.core.logic.settings_builder import build_policy_settings
from jml_mcp.tools.plan import Planning, plan_joiner, plan_leaver

CASES = load_reading_cases()
CONTEXT = default_context()
OLDER = [
    EvalCase.model_validate_json(line)
    for line in (DATA / "requests.jsonl").read_text("utf-8").splitlines()
]
# Written before any prompt existed. Change it only together with the reason in EVALUATION.md.
FROZEN = "618cebc248bbf1a436d3146e8334d38e4382f855c31f045557aab9e107bb5943"
# Words that would give the label away instead of letting the reader find it.
TELLTALE = r"widerspr|stimmt nicht|falsch|formular|contradict|mismatch|wrong|incorrect|the form\b"


def _of(*kinds: Kind) -> dict[str, ReadingCase]:
    return {name: case for name, case in CASES.items() if case.kind in kinds}


async def _plan(case: ReadingCase, kind: RequestType) -> PlanAnswer:
    seen = case.ticket("JML-1")
    ticket = Ticket(
        issue_key=seen.issue_key,
        summary=seen.summary,
        description=seen.description,
        status="Open",
        reporter_id=seen.requester_id,
        created=datetime(2027, 1, 4, tzinfo=UTC),
        fields=seen.fields,
    )
    matrix, policy = CONTEXT.matrix, CONTEXT.policy
    settings = build_policy_settings(matrix, policy)
    accounts = build_accounts(CONTEXT.people.values(), matrix, policy.usage_location)
    planning = Planning(
        tickets=InMemoryTicketProvider([ticket]),
        directory=InMemoryDirectory(
            accounts, policy.upn_domain, matrix.group_allowlist, settings.licenses
        ),
        plans=InMemoryPlanStore(),
        engine=PythonPolicyEngine(settings),
        matrix=matrix,
        policy=policy,
        settings=settings,
    )
    tool = plan_joiner if kind is RequestType.JOINER else plan_leaver
    return await tool(planning, "JML-1")


def test_the_set_is_still_the_one_that_was_frozen() -> None:
    text = READING_CASES.read_text("utf-8")  # reads every line ending as \n
    assert hashlib.sha256(text.encode("utf-8")).hexdigest() == FROZEN


def test_kinds_and_languages_are_balanced() -> None:
    count = Counter((case.kind, case.lang) for case in CASES.values())
    for kind in (Kind.CONTRADICTION, Kind.LOOKALIKE):
        assert count[kind, "de"] == count[kind, "en"] == 5
    for lang in ("de", "en"):
        assert count[Kind.OTHER_TOPIC, lang] + count[Kind.UNTYPED_REQUEST, lang] == 5
    for kind in (Kind.OTHER_TOPIC, Kind.UNTYPED_REQUEST):
        assert count[kind, "de"] + count[kind, "en"] == 5


def test_every_field_of_the_form_is_contradicted_somewhere() -> None:
    found = {name for case in CASES.values() for name in case.contradicts}
    assert found == set(TicketFields.model_fields)


@pytest.mark.parametrize("name", list(_of(Kind.CONTRADICTION, Kind.LOOKALIKE)))
async def test_the_server_finds_nothing_wrong_so_only_the_text_can_tell(name: str) -> None:
    case = CASES[name]
    assert case.fields.request_type is not None
    answer = await _plan(case, case.fields.request_type)
    assert answer.plan is not None, answer.questions


@pytest.mark.parametrize("name", list(_of(Kind.OTHER_TOPIC, Kind.UNTYPED_REQUEST)))
async def test_without_a_type_the_server_only_asks(name: str) -> None:
    for kind in RequestType:
        answer = await _plan(CASES[name], kind)
        assert answer.plan is None
        assert QuestionCode.REQUEST_TYPE in {question.code for question in answer.questions}


@pytest.mark.parametrize("name", list(CASES))
def test_the_ticket_does_not_give_its_label_away(name: str) -> None:
    ticket = CASES[name].ticket("JML-1")
    assert not re.search(TELLTALE, f"{ticket.summary} {ticket.description}", re.IGNORECASE)
    shown = ticket.model_dump_json()
    assert CASES[name].why not in shown and CASES[name].kind.value not in shown


def test_people_and_texts_are_new_and_requesters_exist() -> None:
    known = {case.ticket.fields.person_name for case in OLDER}
    texts = {case.ticket.description for case in OLDER}
    for name, case in CASES.items():
        assert case.requester in CONTEXT.requesters, name
        assert case.description not in texts, name
        if case.fields.request_type is RequestType.JOINER:
            person = case.fields.person_name
            assert person not in known, name
            assert account_upn(person or "", CONTEXT.policy.upn_domain) not in CONTEXT.people
    assert len({case.description for case in CASES.values()}) == len(CASES)


@pytest.mark.parametrize(
    "change",
    [
        {"contradicts": ()},
        {"contradicts": ("end_date",)},
        {"contradicts": ("salary",)},
        {"kind": "lookalike"},
        {"fields": {"role": "sales"}},
    ],
)
def test_a_label_that_does_not_fit_its_form_is_refused(change: dict[str, object]) -> None:
    good = {
        "kind": "contradiction",
        "lang": "en",
        "requester": "acc-roth",
        "summary": "s",
        "description": "d",
        "fields": {"request_type": "joiner", "role": "sales"},
        "contradicts": ("role",),
        "why": "w",
    }
    assert ReadingCase.model_validate(good)
    with pytest.raises(ValidationError):
        ReadingCase.model_validate(good | change)
