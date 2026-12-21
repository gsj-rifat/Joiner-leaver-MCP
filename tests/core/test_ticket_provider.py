# Copyright 2026 Golam Sarowar Jahan Rifat
# SPDX-License-Identifier: Apache-2.0

"""The base class checks the key, so no implementation can build a URL from an unchecked one."""

from datetime import UTC, datetime

import pytest

from jml_mcp.core.entities.ticket import Ticket
from jml_mcp.core.interfaces.tickets import TicketNotFound, TicketProvider


class _Spy(TicketProvider):
    def __init__(self) -> None:
        self.fetched: list[str] = []

    async def _fetch_ticket(self, issue_key: str) -> Ticket:
        self.fetched.append(issue_key)
        return Ticket(
            issue_key=issue_key,
            summary="s",
            description="d",
            status="Open",
            reporter_id="acc-keller",
            created=datetime(2026, 12, 11, tzinfo=UTC),
        )


@pytest.mark.parametrize("key", ["hr-1", "HR-1/../x", "HR-1 ", "HR-1?x=1", "", "\uff28\uff32-1"])
async def test_an_invalid_key_never_reaches_the_implementation(key: str) -> None:
    spy = _Spy()
    with pytest.raises(TicketNotFound):
        await spy.get_ticket(key)
    assert spy.fetched == []


async def test_an_invalid_key_is_not_echoed_in_the_error() -> None:
    with pytest.raises(TicketNotFound) as raised:
        await _Spy().get_ticket("hr-1?token=secret")
    assert "secret" not in str(raised.value)


async def test_a_valid_key_is_passed_on_unchanged() -> None:
    spy = _Spy()
    assert (await spy.get_ticket("HR-7")).issue_key == "HR-7"
    assert spy.fetched == ["HR-7"]


def test_an_implementation_must_provide_the_fetch() -> None:
    class _Incomplete(TicketProvider):
        pass

    with pytest.raises(TypeError):
        _Incomplete()  # type: ignore[abstract]
