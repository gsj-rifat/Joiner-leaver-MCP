# Copyright 2026 Golam Sarowar Jahan Rifat
# SPDX-License-Identifier: Apache-2.0

"""The demo runs the real agent and server, so it must keep telling the truth about both."""

import pytest

from jml_mcp.demo import play


async def _played(capsys: pytest.CaptureFixture[str], *, write: bool) -> str:
    await play(write=write)
    return capsys.readouterr().out


async def test_the_dry_run_changes_no_account(capsys: pytest.CaptureFixture[str]) -> None:
    text = await _played(capsys, write=False)
    assert "start date (2027-03-01)" in text  # the contradiction was asked about
    assert "APPROVER_NOT_ALLOWED" in text
    assert "DRY RUN: nothing was changed" in text
    assert "lena.wagner@test.example.com: no account" in text
    assert "felix.neumann@test.example.com: disabled" not in text


async def test_with_write_the_invented_directory_changes_at_the_right_time(
    capsys: pytest.CaptureFixture[str],
) -> None:
    text = await _played(capsys, write=True)
    leaver = [line for line in text.splitlines() if "felix.neumann@test.example.com: " in line]
    assert ["enabled" in line for line in leaver] == [True, True, False, False]
    assert ["M365_BUSINESS_STANDARD" in line for line in leaver] == [True, True, True, False]
    assert "waiting for time until 2027-01-31 18:00" in text
    assert "waiting for time until 2027-03-02 00:00" in text
    assert text.count("All steps are done.") == 2
