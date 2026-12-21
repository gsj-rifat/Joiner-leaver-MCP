# Copyright 2026 Golam Sarowar Jahan Rifat
# SPDX-License-Identifier: Apache-2.0

"""DRY_RUN must decide, in one place, whether a write can reach the directory."""

from pathlib import Path

import pytest

from jml_mcp.adapters.graph.dry_run import DryRunDirectory
from jml_mcp.adapters.graph.in_memory import InMemoryDirectory
from jml_mcp.core.entities.directory import ChangeOutcome
from jml_mcp.infrastructure.config import Settings
from jml_mcp.infrastructure.container import build_directory

CONFIG_DIR = Path(__file__).resolve().parents[2] / "config"
CONTRACTOR = "tim.bauer@test.example.com"


def make(**fields: object) -> Settings:
    return Settings(_env_file=None, config_dir=CONFIG_DIR, **fields)  # type: ignore[arg-type]


def test_dry_run_true_wraps_the_writer(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("DRY_RUN", raising=False)
    directory = build_directory(make(dry_run=True))
    assert isinstance(directory.writer_for_plan(), DryRunDirectory)
    assert isinstance(directory.reader, InMemoryDirectory)


def test_dry_run_gives_every_plan_its_own_wrapper() -> None:
    """A wrapper remembers what it simulated, so sharing one would leak between tickets."""
    directory = build_directory(make(dry_run=True))
    assert directory.writer_for_plan() is not directory.writer_for_plan()


def test_dry_run_is_the_default_when_nothing_is_set(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("DRY_RUN", raising=False)
    assert isinstance(build_directory(make()).writer_for_plan(), DryRunDirectory)


def test_dry_run_false_does_not_wrap_the_writer() -> None:
    directory = build_directory(make(dry_run=False))
    writer = directory.writer_for_plan()
    assert not isinstance(writer, DryRunDirectory)
    assert writer is directory.reader and directory.writer_for_plan() is writer


async def test_a_write_in_dry_run_leaves_the_directory_as_it_was() -> None:
    directory = build_directory(make(dry_run=True))
    before = await directory.reader.get_account(CONTRACTOR)
    result = await directory.writer_for_plan().add_group(CONTRACTOR, "GRP-Sales")
    assert result.outcome is ChangeOutcome.SIMULATED
    assert await directory.reader.get_account(CONTRACTOR) == before


async def test_a_write_without_dry_run_changes_the_fake() -> None:
    directory = build_directory(make(dry_run=False))
    result = await directory.writer_for_plan().add_group(CONTRACTOR, "GRP-Sales")
    account = await directory.reader.get_account(CONTRACTOR)
    assert result.outcome is ChangeOutcome.APPLIED
    assert account is not None and "GRP-Sales" in account.groups


async def test_the_demo_directory_holds_the_people_of_the_synthetic_company() -> None:
    directory = build_directory(make())
    account = await directory.reader.get_account(CONTRACTOR)
    assert account is not None and account.groups == {"GRP-Contractors"}
    assert account.licenses == {"M365_BUSINESS_BASIC"} and account.usage_location == "DE"
