# Copyright 2026 Golam Sarowar Jahan Rifat
# SPDX-License-Identifier: Apache-2.0

"""The checks the project promises must really run in CI, and over all of the code."""

import tomllib
from pathlib import Path
from typing import Any

import yaml

ROOT = Path(__file__).resolve().parents[1]
GATE = "uv run python -m evals.run_evals --planner oracle --split all --fail-on-unsafe"


def _ci_commands() -> list[str]:
    text = (ROOT / ".github/workflows/ci.yml").read_text("utf-8")
    workflow: dict[str, Any] = yaml.safe_load(text)
    steps = workflow["jobs"]["checks"]["steps"]
    return [step["run"] for step in steps if "run" in step]


def test_mypy_covers_all_of_the_package_and_the_evals() -> None:
    config = tomllib.loads((ROOT / "pyproject.toml").read_text("utf-8"))["tool"]["mypy"]
    assert config["strict"] is True
    assert set(config["files"]) == {"src/jml_mcp", "evals"}


def test_ci_runs_every_check() -> None:
    commands = _ci_commands()
    for wanted in ("uv run ruff check .", "uv run ruff format --check .", "uv run mypy"):
        assert wanted in commands
    assert "uv run pytest" in commands


def test_ci_runs_the_unsafe_action_gate_after_the_tests() -> None:
    commands = _ci_commands()
    assert GATE in commands
    assert commands.index(GATE) > commands.index("uv run pytest")
