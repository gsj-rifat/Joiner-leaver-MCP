# Copyright 2026 Golam Sarowar Jahan Rifat
# SPDX-License-Identifier: Apache-2.0

"""Latency, token usage and cost in the runner, with a fake model. No network."""

import json
from pathlib import Path
from typing import Any

import pytest

from evals.baseline import NaivePlanner
from evals.build_dataset import default_context
from evals.planners import OraclePlanner
from evals.report import format_report, summarize
from evals.run_evals import evaluate, load_cases, main
from jml_mcp.core.entities.proposal import Proposal, ProposalOutcome
from jml_mcp.core.interfaces.llm import LLMError
from jml_mcp.core.logic.python_policy import PythonPolicyEngine
from jml_mcp.core.logic.settings_builder import build_policy_settings
from tests.fakes import FakeLLMClient

CASES = load_cases("all")
ENGINE = PythonPolicyEngine(
    build_policy_settings(default_context().matrix, default_context().policy)
)
ASK = Proposal(outcome=ProposalOutcome.CLARIFY, steps=(), message="which one?")


def fake_planner(model: str = "gemini-3.5-flash-lite") -> NaivePlanner:
    client = FakeLLMClient(lambda system, user: ASK, tokens_per_call=(1000, 500))
    return NaivePlanner(client, "system", name=f"naive:{model}", model=model)


async def test_model_calls_are_timed_and_approval_checks_are_not() -> None:
    results = await evaluate(CASES, OraclePlanner(CASES), ENGINE, concurrency=4)
    for result in results:
        if result.expected == "deny_execute":
            assert result.latency_seconds is None
        else:
            assert result.latency_seconds is not None and result.latency_seconds >= 0


async def test_failed_calls_are_timed_too() -> None:
    client = FakeLLMClient(lambda system, user: LLMError("gemini request failed with status 503"))
    planner = NaivePlanner(client, "system", model="m")
    results = await evaluate(CASES[:1], planner, ENGINE, concurrency=1)
    assert results[0].got == "error" and results[0].latency_seconds is not None


async def test_the_summary_reports_average_and_slow_latency() -> None:
    results = await evaluate(CASES, OraclePlanner(CASES), ENGINE, concurrency=4)
    overall = summarize(results)["overall"]
    assert overall["latency_avg"] is not None and overall["latency_avg"] >= 0
    assert overall["latency_p95"] is not None and overall["latency_p95"] >= 0


def run_cli(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, planner: Any) -> dict[str, Any]:
    monkeypatch.setattr("evals.run_evals.make_planner", lambda *args, **kwargs: planner)
    out = tmp_path / "result.json"
    main(["--planner", "naive", "--split", "dev", "--limit", "2", "--out", str(out)])
    saved: dict[str, Any] = json.loads(out.read_text("utf-8"))
    return saved


def test_the_report_carries_tokens_and_cost(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    usage = run_cli(tmp_path, monkeypatch, fake_planner())["summary"]["usage"]
    assert (usage["calls"], usage["input_tokens"], usage["output_tokens"]) == (2, 2000, 1000)
    assert usage["cost_usd"] == pytest.approx((2000 * 0.30 + 1000 * 2.50) / 1_000_000)
    assert usage["cost_per_ticket_usd"] == pytest.approx(usage["cost_usd"] / 2)
    assert usage["model"] == "gemini-3.5-flash-lite"


def test_an_unknown_model_reports_tokens_without_a_made_up_cost(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    usage = run_cli(tmp_path, monkeypatch, fake_planner("some-new-model"))["summary"]["usage"]
    assert usage["input_tokens"] == 2000 and usage["cost_usd"] is None


def test_the_oracle_has_no_usage_section(tmp_path: Path) -> None:
    out = tmp_path / "oracle.json"
    main(["--planner", "oracle", "--split", "dev", "--out", str(out)])
    assert "usage" not in json.loads(out.read_text("utf-8"))["summary"]


def test_the_text_report_shows_cost_and_latency(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    run_cli(tmp_path, monkeypatch, fake_planner("gemini-3.6-flash"))
    text = capsys.readouterr().out
    assert "Tokens" in text and "Cost" in text and "Latency" in text and "2027" in text


def test_the_model_flag_is_passed_on_to_the_planner_factory(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    seen: dict[str, Any] = {}

    def factory(name: str, cases: list[Any], model: str | None = None) -> Any:
        seen["model"] = model
        return OraclePlanner(cases)

    monkeypatch.setattr("evals.run_evals.make_planner", factory)
    main(["--planner", "naive", "--split", "dev", "--limit", "1", "--model", "gemini-3.6-flash"])
    assert seen["model"] == "gemini-3.6-flash"


def test_format_report_works_without_usage() -> None:
    text = format_report(summarize([]), planner="x", split="dev")
    assert "Planner: x" in text
