# Copyright 2026 Golam Sarowar Jahan Rifat
# SPDX-License-Identifier: Apache-2.0

"""Scores the runbook search. Run: uv run python -m evals.run_retrieval"""

import argparse
import asyncio
import json
import sys
from collections.abc import Sequence
from pathlib import Path
from typing import Any

from evals.build_dataset import ROOT
from evals.retrieval import Lookup, best_fixed_answer, load_questions, score, ticket_lookups
from evals.run_evals import load_cases
from jml_mcp.core.interfaces.retriever import MAX_RESULTS, Retriever
from jml_mcp.infrastructure.container import build_retriever

CUTOFFS = (1, 3, 5)
_COLUMNS = f"{'query':<26}{'lang':<6}{'k':>2}{'hit rate':>16}{'found':>8}{'per section':>13}"


async def _citations(retriever: Retriever, lookups: Sequence[Lookup]) -> list[tuple[str, ...]]:
    return [
        tuple(passage.citation for passage in await retriever.search(lookup.query, MAX_RESULTS))
        for lookup in lookups
    ]


def _rows(
    source: str, lookups: Sequence[Lookup], answers: Sequence[Sequence[str]]
) -> list[dict[str, Any]]:
    rows = []
    for language in ("de", "en"):
        own = [
            (lookup, answer)
            for lookup, answer in zip(lookups, answers, strict=True)
            if lookup.language == language
        ]
        for k in CUTOFFS:
            result = score([lookup for lookup, _ in own], [answer for _, answer in own], k)
            rows.append({"source": source, "language": language, "k": k, **result.model_dump()})
    return rows


async def measure(retriever: Retriever, split: str) -> list[dict[str, Any]]:
    cases = load_cases(split)
    tickets, questions = ticket_lookups(cases, form=False), load_questions()
    with_form = ticket_lookups(cases, form=True)
    rows = _rows("tickets", tickets, await _citations(retriever, tickets))
    rows += _fixed("tickets, fixed answer", tickets)
    rows += _rows("tickets with form", with_form, await _citations(retriever, with_form))
    rows += _rows("questions", questions, await _citations(retriever, questions))
    return rows + _fixed("questions, fixed answer", questions)


def _fixed(source: str, lookups: Sequence[Lookup]) -> list[dict[str, Any]]:
    return _rows(source, lookups, [best_fixed_answer(lookups, max(CUTOFFS))] * len(lookups))


def format_rows(rows: Sequence[dict[str, Any]], split: str) -> str:
    lines = [f"Runbook search   Split: {split} (the questions have no split)", "", _COLUMNS]
    for row in rows:
        rate = f"{row['hits']}/{row['cases']} ({row['hits'] / row['cases']:.0%})"
        lines.append(
            f"{row['source']:<26}{row['language']:<6}{row['k']:>2}{rate:>16}"
            f"{row['found']:>8.0%}{row['per_section']:>13.0%}"
        )
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Score the runbook search per language.")
    parser.add_argument("--split", choices=["dev", "heldout", "all"], default="dev")
    parser.add_argument("--out", type=Path, help="write a JSON report here")
    args = parser.parse_args(argv)
    retriever = build_retriever(ROOT / "docs" / "runbooks")
    rows = asyncio.run(measure(retriever, args.split))
    sys.stdout.write(format_rows(rows, args.split) + "\n")
    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        payload = {"split": args.split, "rows": rows}
        args.out.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
