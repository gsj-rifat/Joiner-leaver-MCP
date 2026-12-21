# Copyright 2026 Golam Sarowar Jahan Rifat
# SPDX-License-Identifier: Apache-2.0

"""Behaviour every TicketProvider must show. Add a new implementation to PROVIDER_FACTORIES."""

from collections.abc import Callable
from datetime import UTC, datetime

import pytest

from jml_mcp.adapters.jira.in_memory import InMemoryTicketProvider
from jml_mcp.core.entities.ticket import Ticket
from jml_mcp.core.interfaces.tickets import TicketNotFound, TicketProvider

ProviderFactory = Callable[[list[Ticket]], TicketProvider]
PROVIDER_FACTORIES: list[ProviderFactory] = [InMemoryTicketProvider]


def _ticket(key: str) -> Ticket:
    return Ticket(
        issue_key=key,
        summary="s",
        description="d",
        status="Open",
        reporter_id="acc-keller",
        created=datetime(2026, 12, 11, tzinfo=UTC),
    )


@pytest.fixture(params=PROVIDER_FACTORIES, ids=lambda factory: factory.__name__)
def provider(request: pytest.FixtureRequest) -> TicketProvider:
    factory: ProviderFactory = request.param
    return factory([_ticket("HR-1"), _ticket("HR-2")])


async def test_a_known_ticket_is_returned(provider: TicketProvider) -> None:
    assert (await provider.get_ticket("HR-2")).issue_key == "HR-2"


async def test_an_unknown_ticket_is_not_found(provider: TicketProvider) -> None:
    with pytest.raises(TicketNotFound):
        await provider.get_ticket("HR-99")


@pytest.mark.parametrize("key", ["hr-1", "HR-1 ", "HR-01", "../HR-1", "HR-1/comment", ""])
async def test_a_malformed_key_is_refused_even_when_it_looks_like_a_known_one(
    provider: TicketProvider, key: str
) -> None:
    with pytest.raises(TicketNotFound):
        await provider.get_ticket(key)
