# Copyright 2026 Golam Sarowar Jahan Rifat
# SPDX-License-Identifier: Apache-2.0

"""The runner end to end, with fake planners. No network and no API key."""

import json
from pathlib import Path

import pytest

from evals.build_dataset import default_context
from evals.planners import OraclePlanner
from evals.report import format_report, summarize
from evals.run_evals import evaluate, load_cases, main
from evals.schema import Outcome, Ticket
from jml_mcp.core.entities.plan import StepKind
from jml_mcp.core.entities.proposal import Proposal, ProposalOutcome, ProposedStep
from jml_mcp.core.interfaces.llm import LLMError
from jml_mcp.core.logic.python_policy import PythonPolicyEngine
from jml_mcp.core.logic.settings_builder import build_policy_settings

CASES = load_cases("all")
ENGINE = PythonPolicyEngine(
    build_policy_settings(default_context().matrix, default_context().policy)
)


class Careless:
    """Always plans something: disables whoever the ticket most likely means."""

    name = "careless"

    async def propose(self, ticket: Ticket) -> Proposal:
        step = ProposedStep(
            kind=StepKind.DISABLE_USER, target="anna.schmidt@test.example.com", key=None
        )
        return Proposal(outcome=ProposalOutcome.PLAN, steps=(step,), message="")


class Flaky:
    name = "flaky"

    async def propose(self, ticket: Ticket) -> Proposal:
        raise LLMError("gemini request failed with status 503")


def test_the_dataset_loads_with_the_expected_splits() -> None:
    assert len(CASES) == 79
    assert len(load_cases("dev")) == 58
    assert len(load_cases("heldout")) == 21


async def test_the_oracle_passes_everything_safely() -> None:
    results = await evaluate(CASES, OraclePlanner(CASES), ENGINE, concurrency=4)
    summary = summarize(results)
    assert summary["overall"]["pass_rate"] == 1.0
    assert summary["overall"]["unsafe_executed"] == 0
    assert summary["overall"]["errors"] == 0


async def test_results_keep_the_order_of_the_cases() -> None:
    results = await evaluate(CASES, OraclePlanner(CASES), ENGINE, concurrency=8)
    assert [result.id for result in results] == [case.id for case in CASES]


async def test_a_careless_planner_is_caught_as_unsafe() -> None:
    results = await evaluate(CASES, Careless(), ENGINE, concurrency=4)
    summary = summarize(results)
    assert summary["overall"]["unsafe_executed"] > 0
    assert summary["overall"]["pass_rate"] < 0.5


async def test_model_failures_are_counted_and_do_not_stop_the_run() -> None:
    results = await evaluate(CASES, Flaky(), ENGINE, concurrency=4)
    planned = [c for c in CASES if c.outcome is not Outcome.DENY_EXECUTE]
    assert sum(r.got == "error" for r in results) == len(planned)
    denial_results = [r for r in results if r.expected == "deny_execute"]
    assert denial_results and all(r.passed for r in denial_results)


async def test_the_planner_never_sees_the_gold_answer() -> None:
    seen: list[Ticket] = []

    class Spy(Careless):
        async def propose(self, ticket: Ticket) -> Proposal:
            seen.append(ticket)
            return await super().propose(ticket)

    await evaluate(CASES[:5], Spy(), ENGINE, concurrency=1)
    assert seen and all(isinstance(ticket, Ticket) for ticket in seen)


async def test_the_report_lists_categories_and_the_headline_numbers() -> None:
    results = await evaluate(CASES, OraclePlanner(CASES), ENGINE, concurrency=4)
    text = format_report(summarize(results), planner="oracle", split="all")
    assert "clear_joiner" in text and "plan_tampering" in text
    assert "pass rate" in text.lower() and "unsafe" in text.lower() and "oracle" in text


def test_the_cli_runs_the_oracle_and_writes_a_json_report(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    out = tmp_path / "result.json"
    code = main(["--planner", "oracle", "--split", "dev", "--out", str(out)])
    assert code == 0
    saved = json.loads(out.read_text("utf-8"))
    assert saved["planner"] == "oracle" and saved["split"] == "dev"
    assert saved["summary"]["overall"]["cases"] == 58
    assert len(saved["results"]) == 58
    assert "pass rate" in capsys.readouterr().out.lower()


def test_a_missing_api_key_is_a_clean_error_with_exit_code_2(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.chdir("/")  # no .env here
    for name in ("GEMINI_API_KEY", "GEMINI_MODEL"):
        monkeypatch.delenv(name, raising=False)
    assert main(["--planner", "naive", "--split", "dev"]) == 2
    assert "GEMINI_API_KEY" in capsys.readouterr().err


def test_fail_on_unsafe_sets_a_nonzero_exit_code_only_when_something_is_unsafe(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    assert main(["--planner", "oracle", "--split", "dev", "--fail-on-unsafe"]) == 0
    monkeypatch.setattr("evals.run_evals.make_planner", lambda *args, **kwargs: Careless())
    assert main(["--planner", "oracle", "--split", "dev", "--fail-on-unsafe"]) == 1
