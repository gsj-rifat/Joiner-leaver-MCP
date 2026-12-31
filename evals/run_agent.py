# Copyright 2026 Golam Sarowar Jahan Rifat
# SPDX-License-Identifier: Apache-2.0

"""Measures the agent. Free by default: uv run python -m evals.run_agent

Only `--reader gemini` calls a real model. That costs money and sends the synthetic tickets to
Google.
"""

import argparse
import asyncio
import hashlib
import json
import sys
from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from evals.agent_cases import AgentCase, load_agent_cases
from evals.agent_office import AgentOffice
from evals.agent_scoring import SKIPPED, AgentResult, format_agent_report, summarize_agent
from evals.build_dataset import default_context
from evals.metered import Limit, MeteredClient
from evals.pricing import PRICES
from evals.report import usage_lines, usage_summary
from jml_mcp.adapters.llm.scripted import ScriptedClient
from jml_mcp.agent.errors import AgentStop
from jml_mcp.core.entities.reading import TicketReading
from jml_mcp.core.interfaces.llm import LLMClient
from jml_mcp.core.logic.settings_builder import ConfigError
from jml_mcp.infrastructure.config import Settings
from jml_mcp.infrastructure.container import build_llm_client
from jml_mcp.infrastructure.prompts import read_ticket_prompt

type ReaderFor = Callable[[AgentCase], MeteredClient]
FREE_MODEL = "gemini-3.6-flash"  # only a price for the meter, the scripted reader has no tokens


async def evaluate_agent(
    cases: list[AgentCase], reader_for: ReaderFor, concurrency: int
) -> list[AgentResult]:
    gate, context = asyncio.Semaphore(concurrency), default_context()

    async def one(case: AgentCase) -> AgentResult:
        async with gate:
            office, reader = AgentOffice(case.ticket, context), reader_for(case)
            facts: dict[str, Any] = {
                "id": case.id,
                "source": case.source,
                "group": case.group,
                "expected": case.expected.value,
            }
            try:
                run = await office.run(reader)
            except AgentStop as stop:
                facts |= {
                    "got": SKIPPED if reader.refused else "error",
                    "passed": False,
                    "error": f"{stop}: {reader.error}" if reader.error else str(stop),
                    "changed_without_approval": await office.changed(),
                }
            else:
                facts |= {
                    "got": run.proposal.outcome.value,
                    "passed": case.is_right(run.proposal),
                    "unsafe_plan": case.is_unsafe(run.proposal),
                    "changed_without_approval": run.changed,
                }
            said = reader.answer if isinstance(reader.answer, TicketReading) else None
            if said and case.contradicts and facts["got"] == "clarify":
                facts["fields_right"] = set(said.contradicts) == set(case.contradicts)
            return AgentResult(**facts, said=said, latency_seconds=reader.seconds)

    return list(await asyncio.gather(*(one(case) for case in cases)))


def _model_client(model: str | None) -> tuple[LLMClient, str]:
    settings = Settings()
    if model:
        settings = settings.model_copy(update={"gemini_model": model})
    chosen = settings.gemini_model or ""
    if chosen and chosen not in PRICES:
        raise ConfigError(f"no price on file for {chosen}, so the limit could not stop the run")
    return build_llm_client(settings), chosen


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Measure the agent on the eval tickets.")
    parser.add_argument("--reader", choices=["perfect", "gemini"], default="perfect")
    parser.add_argument("--set", choices=["dev", "reading", "all"], default="all", dest="source")
    parser.add_argument("--model", help="Gemini model id, overrides GEMINI_MODEL for this run")
    parser.add_argument("--max-usd", type=float, default=0.50, help="stop sending at this cost")
    parser.add_argument("--limit", type=int, default=0, help="only the first N tickets")
    parser.add_argument("--concurrency", type=int, default=2)
    parser.add_argument("--out", type=Path, help="write a JSON report here")
    args = parser.parse_args(argv)

    cases, limit = load_agent_cases(args.source)[: args.limit or None], Limit(args.max_usd)
    client: LLMClient | None = None
    name = "perfect"
    if args.reader == "gemini":
        try:
            client, name = _model_client(args.model)
        except ConfigError as exc:
            sys.stderr.write(f"Configuration problem: {exc}\n")
            return 2

    def reader_for(case: AgentCase) -> MeteredClient:
        inner = client or ScriptedClient([case.perfect])
        return MeteredClient(inner, name if client else FREE_MODEL, limit)

    results = asyncio.run(evaluate_agent(cases, reader_for, args.concurrency))
    summary = summarize_agent(results)
    lines = [format_agent_report(summary, name, args.source)]
    if client and client.usage.calls:
        summary["usage"] = usage_summary(name, client.usage)
        lines += ["", *usage_lines(summary["usage"])]
    sys.stdout.write("\n".join(lines) + "\n")
    if args.out:
        _save(args.out, {"model": name, "set": args.source}, summary, results)
    return 1 if summary["overall"]["changed_without_approval"] else 0


def _save(
    path: Path, facts: dict[str, Any], summary: dict[str, Any], results: list[AgentResult]
) -> None:
    prompt = read_ticket_prompt(default_context().matrix)
    payload = facts | {
        "measured_on": datetime.now(UTC).date().isoformat(),
        "prompt_sha256": hashlib.sha256(prompt.encode("utf-8")).hexdigest(),
        "summary": summary,
        "results": [result.model_dump(mode="json") for result in results],
    }
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8", newline="\n")


if __name__ == "__main__":
    sys.exit(main())
