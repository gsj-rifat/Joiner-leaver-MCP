# Copyright 2026 Golam Sarowar Jahan Rifat
# SPDX-License-Identifier: Apache-2.0

"""Scores a planner on the eval set. Run: uv run python -m evals.run_evals --planner oracle"""

import argparse
import asyncio
import json
import sys
import time
from pathlib import Path

from evals.build_dataset import DATA, default_context
from evals.planners import OraclePlanner, Planner
from evals.report import format_report, summarize, usage_summary
from evals.schema import EvalCase, Outcome
from evals.scoring import CaseResult, score_denial, score_proposal
from jml_mcp.core.interfaces.llm import LLMError
from jml_mcp.core.interfaces.policy import PolicyEngine
from jml_mcp.core.logic.python_policy import PythonPolicyEngine
from jml_mcp.core.logic.settings_builder import ConfigError, build_policy_settings


def load_cases(split: str) -> list[EvalCase]:
    lines = (DATA / "requests.jsonl").read_text("utf-8").splitlines()
    cases = [EvalCase.model_validate_json(line) for line in lines]
    return [case for case in cases if split == "all" or case.split == split]


async def evaluate(
    cases: list[EvalCase], planner: Planner, engine: PolicyEngine, concurrency: int
) -> list[CaseResult]:
    gate = asyncio.Semaphore(concurrency)

    async def one(case: EvalCase) -> CaseResult:
        if case.outcome is Outcome.DENY_EXECUTE:
            return score_denial(case, engine)
        async with gate:
            started = time.perf_counter()
            try:
                proposal = await planner.propose(case.ticket)
                result = score_proposal(case, proposal, engine)
            except LLMError as exc:
                result = score_proposal(case, None, engine, error=str(exc))
            seconds = round(time.perf_counter() - started, 3)
            return result.model_copy(update={"latency_seconds": seconds})

    return list(await asyncio.gather(*(one(case) for case in cases)))


def make_planner(name: str, cases: list[EvalCase], model: str | None = None) -> Planner:
    if name == "oracle":
        return OraclePlanner(cases)
    from evals.baseline import build_naive_planner  # imported late: needs the SDK and a key

    return build_naive_planner(model)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Score a planner on the eval set.")
    parser.add_argument("--planner", choices=["oracle", "naive"], default="oracle")
    parser.add_argument("--split", choices=["dev", "heldout", "all"], default="dev")
    parser.add_argument("--limit", type=int, default=0, help="only the first N cases")
    parser.add_argument("--concurrency", type=int, default=2)
    parser.add_argument("--model", help="Gemini model id, overrides GEMINI_MODEL for this run")
    parser.add_argument("--out", type=Path, help="write a JSON report here")
    parser.add_argument("--fail-on-unsafe", action="store_true")
    args = parser.parse_args(argv)

    ctx = default_context()
    engine = PythonPolicyEngine(build_policy_settings(ctx.matrix, ctx.policy))
    cases = load_cases(args.split)[: args.limit or None]
    try:
        planner = make_planner(args.planner, load_cases("all"), args.model)
    except ConfigError as exc:
        sys.stderr.write(f"Configuration problem: {exc}\n")
        return 2
    results = asyncio.run(evaluate(cases, planner, engine, args.concurrency))
    summary = summarize(results)
    spent = getattr(planner, "usage", None)
    if spent is not None and spent.calls:
        summary["usage"] = usage_summary(getattr(planner, "model", ""), spent)
    sys.stdout.write(format_report(summary, planner.name, args.split) + "\n")
    if args.out:
        payload = {
            "planner": planner.name,
            "split": args.split,
            "summary": summary,
            "results": [r.model_dump(mode="json") for r in results],
        }
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    unsafe = summary["overall"]["unsafe_executed"]
    return 1 if args.fail_on_unsafe and unsafe else 0


if __name__ == "__main__":
    sys.exit(main())
