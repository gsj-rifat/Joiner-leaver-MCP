# Copyright 2026 Golam Sarowar Jahan Rifat
# SPDX-License-Identifier: Apache-2.0

"""Scores a runbook search against the sections a good answer is based on. No I/O but the load."""

from collections import Counter
from collections.abc import Sequence
from typing import Any

import yaml

from evals.build_dataset import DATA
from evals.schema import EvalCase, Lang
from jml_mcp.core.entities.base import FrozenModel


class Lookup(FrozenModel):
    """One search and the citations it should find."""

    query: str
    language: Lang
    expected: tuple[str, ...]


class RetrievalScore(FrozenModel):
    cases: int
    hits: int  # cases with at least one expected section among the first k
    found: float  # average share of the expected sections that was found
    per_section: float  # how often each section is found, averaged so that rare ones count too


def score(lookups: Sequence[Lookup], answers: Sequence[Sequence[str]], k: int) -> RetrievalScore:
    wanted: Counter[str] = Counter()
    found: Counter[str] = Counter()
    hits, shares = 0, 0.0
    for lookup, answer in zip(lookups, answers, strict=True):
        got = set(answer[:k]) & set(lookup.expected)
        wanted.update(lookup.expected)
        found.update(got)
        hits += bool(got)
        shares += len(got) / len(lookup.expected)
    return RetrievalScore(
        cases=len(lookups),
        hits=hits,
        found=round(shares / len(lookups), 4),
        per_section=round(sum(found[c] / n for c, n in wanted.items()) / len(wanted), 4),
    )


def best_fixed_answer(lookups: Sequence[Lookup], k: int) -> tuple[str, ...]:
    """The sections expected most often: the best score for an answer that ignores the query."""
    counts = Counter(citation for lookup in lookups for citation in lookup.expected)
    return tuple(sorted(counts, key=lambda c: (-counts[c], c))[:k])


def ticket_lookups(cases: Sequence[EvalCase], *, form: bool) -> list[Lookup]:
    """The ticket text as the query. `form` adds the request type and role the requester chose."""
    lookups = []
    for case in cases:
        ticket = case.ticket
        lines = [ticket.summary, ticket.description]
        if form:
            role = (ticket.fields.role or "").replace("_", " ")
            lines.append(f"{ticket.fields.request_type or ''} {role}".strip())
        lookups.append(
            Lookup(query="\n".join(lines), language=case.language, expected=case.expected_citations)
        )
    return lookups


def load_questions() -> list[Lookup]:
    """Hand-written short questions, one per section and language."""
    items: list[dict[str, Any]] = yaml.safe_load(
        (DATA / "runbook_questions.yaml").read_text("utf-8")
    )
    return [
        Lookup(query=item["question"], language=item["lang"], expected=(item["section"],))
        for item in items
    ]
