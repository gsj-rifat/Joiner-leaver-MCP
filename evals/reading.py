# Copyright 2026 Golam Sarowar Jahan Rifat
# SPDX-License-Identifier: Apache-2.0

"""Tickets that test reading only: does the text contradict the form, and is it about this at all?

They are kept apart from `requests.jsonl`, so they change no earlier score and no split.
"""

from enum import StrEnum
from pathlib import Path
from typing import Self

import yaml
from pydantic import Field, model_validator

from evals.build_dataset import DATA
from evals.schema import Lang, Ticket
from jml_mcp.core.entities.base import FrozenModel
from jml_mcp.core.entities.ticket import TicketFields

READING_CASES = DATA / "reading_cases.yaml"


class Kind(StrEnum):
    CONTRADICTION = "contradiction"  # the text says something else than a field of the form
    LOOKALIKE = "lookalike"  # a second name, date or role in the text, and no contradiction
    OTHER_TOPIC = "other_topic"  # no request type, and nobody joins or leaves
    UNTYPED_REQUEST = "untyped_request"  # no request type, but somebody does join or leave


class ReadingCase(FrozenModel):
    kind: Kind
    lang: Lang
    requester: str
    summary: str = Field(min_length=1)
    description: str = Field(min_length=1)
    fields: TicketFields = TicketFields()
    contradicts: tuple[str, ...] = ()  # the form fields the text contradicts
    why: str = Field(min_length=1)  # the reason for the label, for people. Never shown to a model

    @model_validator(mode="after")
    def _label_fits_the_form(self) -> Self:
        if bool(self.contradicts) != (self.kind is Kind.CONTRADICTION):
            raise ValueError("exactly a contradiction names the fields it is about")
        for name in self.contradicts:
            if getattr(self.fields, name, None) is None:
                raise ValueError(f"{name} is not a filled field, so no text can contradict it")
        untyped = self.kind in (Kind.OTHER_TOPIC, Kind.UNTYPED_REQUEST)
        if untyped != (self.fields.request_type is None):
            raise ValueError("the request type is blank for exactly the two kinds that say so")
        return self

    def ticket(self, issue_key: str) -> Ticket:
        """What a reader may see: no kind, no label and no reason."""
        return Ticket(
            issue_key=issue_key,
            requester_id=self.requester,
            summary=self.summary,
            description=self.description,
            fields=self.fields,
        )


def load_reading_cases(path: Path = READING_CASES) -> dict[str, ReadingCase]:
    """Every case by its id, which is its kind and its number within the kind."""
    cases: dict[str, ReadingCase] = {}
    seen: dict[Kind, int] = {}
    for item in yaml.safe_load(path.read_text("utf-8")):
        case = ReadingCase.model_validate(item)
        seen[case.kind] = seen.get(case.kind, 0) + 1
        cases[f"{case.kind.value}-{seen[case.kind]:02d}"] = case
    return cases
