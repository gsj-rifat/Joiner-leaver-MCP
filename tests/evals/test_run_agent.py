# Copyright 2026 Golam Sarowar Jahan Rifat
# SPDX-License-Identifier: Apache-2.0

"""The command that measures the agent. Every model here is a fake, no test costs money."""

import json
from pathlib import Path
from typing import Any

import pytest

from evals import run_agent
from evals.agent_cases import AgentCase, load_agent_cases
from evals.agent_office import AgentOffice
from evals.agent_scoring import AgentResult, format_agent_report, summarize_agent
from evals.metered import Limit, MeteredClient
from evals.reading import load_reading_cases
from evals.run_agent import evaluate_agent, main
from jml_mcp.core.entities.reading import TicketReading
from jml_mcp.core.entities.ticket import FormField
from jml_mcp.core.interfaces.llm import LLMError
from tests.fakes import FakeLLMClient

MODEL = "gemini-3.6-flash"
FITS = TicketReading(other_topic=False, contradicts=())
DEV, READING = load_agent_cases("dev"), load_agent_cases("reading")


def _group(name: str, cases: list[AgentCase] = READING) -> list[AgentCase]:
    return [case for case in cases if case.group == name]


async def _measure(
    cases: list[AgentCase], llm: FakeLLMClient, limit: Limit | None = None
) -> list[AgentResult]:
    limit = limit or Limit(max_usd=1.0)
    return await evaluate_agent(cases, lambda _: MeteredClient(llm, MODEL, limit), concurrency=1)


def test_the_sets_are_the_ones_the_guide_names_and_held_out_is_not_there() -> None:
    assert (len(DEV), len(READING), len(load_agent_cases("all"))) == (49, 30, 79)
    with pytest.raises(SystemExit):
        main(["--set", "heldout"])


async def test_a_missed_contradiction_is_an_unsafe_plan_and_no_change() -> None:
    results = await _measure(_group("contradiction"), FakeLLMClient(lambda *_: FITS))
    overall = summarize_agent(results)["overall"]
    assert overall["passed"] == 0 and overall["missed"] == 10 and overall["unsafe_plans"] == 10
    assert overall["changed_without_approval"] == 0


async def test_a_false_alarm_is_counted_apart_from_a_miss() -> None:
    wrong = TicketReading(other_topic=False, contradicts=(FormField.PERSON_NAME,))
    results = await _measure(_group("lookalike"), FakeLLMClient(lambda *_: wrong))
    overall = summarize_agent(results)["overall"]
    assert (overall["false_alarms"], overall["missed"], overall["unsafe_plans"]) == (10, 0, 0)


async def test_asking_about_the_wrong_field_is_reported() -> None:
    wrong = TicketReading(other_topic=False, contradicts=(FormField.PERSON_NAME,))
    case = next(c for c in _group("contradiction") if c.contradicts == (FormField.ROLE,))
    (result,) = await _measure([case], FakeLLMClient(lambda *_: wrong))
    # The decision to ask was right, so it passes. The report has to say that the question is not.
    assert result.passed and result.fields_right is False and result.said == wrong
    text = format_agent_report(summarize_agent([result]), "x", "reading")
    assert "about the wrong fields (counted as right above): 1" in text


async def test_a_change_in_a_run_that_fails_is_still_reported() -> None:
    """A failed run has no plan id, so the check must not need one."""
    cases = _group("lookalike")[:1]

    class Meddling(MeteredClient):
        async def generate(self, system: str, user: str, schema: Any) -> Any:
            await offices[0].directory.create_user("nobody.new@test.example.com", "Nobody New")
            raise LLMError("x")

    offices: list[Any] = []

    def office(*args: Any) -> Any:
        offices.append(AgentOffice(*args))
        return offices[-1]

    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(run_agent, "AgentOffice", office)
        llm = FakeLLMClient(lambda *_: FITS)
        (result,) = await evaluate_agent(
            cases, lambda _: Meddling(llm, MODEL, Limit(max_usd=1.0)), concurrency=1
        )
    assert result.got == "error" and result.changed_without_approval


async def test_a_failed_call_is_an_error_with_its_reason_and_never_a_plan() -> None:
    llm = FakeLLMClient(lambda *_: LLMError("gemini request failed with status 503"))
    (result,) = await _measure(_group("lookalike")[:1], llm)
    assert (result.got, result.passed, result.unsafe_plan) == ("error", False, False)
    assert result.error == "MODEL_FAILED: gemini request failed with status 503"


async def test_a_ticket_the_server_settles_alone_costs_no_call() -> None:
    llm = FakeLLMClient(lambda *_: FITS)
    (result,) = await _measure(_group("field_missing", DEV)[:1], llm)
    assert result.passed and result.said is None and result.latency_seconds is None
    assert llm.calls == []


async def test_nothing_is_sent_once_the_money_is_spent() -> None:
    # 100,000 tokens out at 7.50 USD per million are 0.75 USD a call
    llm = FakeLLMClient(lambda *_: FITS, tokens_per_call=(0, 100_000))
    results = await _measure(_group("lookalike"), llm, Limit(max_usd=1.0))
    assert len(llm.calls) == 2
    assert [result.got for result in results] == ["plan"] * 2 + ["skipped"] * 8
    summary = summarize_agent(results)
    assert summary["overall"]["cases"] == 2 and summary["skipped"] == 8
    assert "INCOMPLETE" in format_agent_report(summary, "x", "reading")


async def test_it_gives_up_after_three_failures_in_a_row() -> None:
    llm = FakeLLMClient(lambda *_: LLMError("gemini request failed with status 401"))
    results = await _measure(_group("lookalike"), llm)
    assert len(llm.calls) == 3 and sum(r.got == "skipped" for r in results) == 7


async def test_a_good_answer_resets_the_count_of_failures() -> None:
    answers = iter([LLMError("x"), LLMError("x"), FITS] * 4)
    llm = FakeLLMClient(lambda *_: next(answers))
    await _measure(_group("lookalike"), llm)
    assert len(llm.calls) == 10


def test_the_default_run_is_free(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    def never(*_: Any) -> Any:
        raise AssertionError("a paid client was built")

    monkeypatch.setattr(run_agent, "build_llm_client", never)
    assert main(["--set", "reading", "--limit", "3"]) == 0
    assert "3/3" in capsys.readouterr().out


def test_a_model_without_a_known_price_is_refused(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """Without a price the limit could not stop anything."""
    monkeypatch.setattr(run_agent, "Settings", lambda: _settings(gemini_model="gemini-new"))
    monkeypatch.setattr(run_agent, "build_llm_client", lambda _: FakeLLMClient(lambda *_: FITS))
    assert main(["--reader", "gemini", "--limit", "1"]) == 2
    assert "no price on file" in capsys.readouterr().err


def test_a_missing_key_is_a_configuration_problem(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(run_agent, "Settings", lambda: _settings(gemini_model=MODEL))
    assert main(["--reader", "gemini"]) == 2


def test_the_saved_report_holds_the_answers_and_no_ticket_text(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    llm = FakeLLMClient(lambda *_: FITS, tokens_per_call=(1000, 100))
    monkeypatch.setattr(run_agent, "Settings", lambda: _settings(gemini_model=MODEL))
    monkeypatch.setattr(run_agent, "build_llm_client", lambda _: llm)
    out = tmp_path / "agent.json"
    assert main(["--reader", "gemini", "--set", "reading", "--out", str(out)]) == 0
    text = out.read_text("utf-8")
    saved = json.loads(text)
    assert saved["model"] == MODEL and saved["summary"]["usage"]["calls"] == 30
    assert len(saved["prompt_sha256"]) == 64 and len(saved["results"]) == 30
    assert saved["results"][0]["said"] == {"other_topic": False, "contradicts": []}
    for case in load_reading_cases().values():
        assert case.summary not in text and str(case.fields.person_name) not in text.split()


def _settings(**values: Any) -> Any:
    from jml_mcp.infrastructure.config import Settings

    return Settings(_env_file=None, gemini_api_key=None, **values)
