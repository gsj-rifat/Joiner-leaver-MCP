# Copyright 2026 Golam Sarowar Jahan Rifat
# SPDX-License-Identifier: Apache-2.0

from collections.abc import Callable, Iterable
from datetime import UTC, datetime, timedelta

from jml_mcp.core.entities.ticket import Ticket, TicketFields
from jml_mcp.core.entities.trail import Note, PlanPost, StatusChange, TicketTrail
from jml_mcp.core.interfaces.tickets import TicketNotFound, TicketSystem


class InMemoryTicketProvider(TicketSystem):
    """A fake ticket system for tests, demos and local runs. It starts with synthetic tickets."""

    def __init__(
        self, tickets: Iterable[Ticket], now: Callable[[], datetime] = lambda: datetime.now(UTC)
    ) -> None:
        self._tickets = {ticket.issue_key: ticket for ticket in tickets}
        self._trails = {key: TicketTrail() for key in self._tickets}
        self._texts: dict[str, tuple[str, ...]] = {}  # the plans only
        self._comments: dict[str, tuple[str, ...]] = {}
        self._now = now
        self._last = datetime.min.replace(tzinfo=UTC)

    async def _fetch_ticket(self, issue_key: str) -> Ticket:
        try:
            return self._tickets[issue_key]
        except KeyError:
            raise TicketNotFound(f"no ticket {issue_key}") from None

    async def _fetch_trail(self, issue_key: str) -> TicketTrail:
        await self._fetch_ticket(issue_key)
        return self._trails[issue_key]

    async def _add_plan(self, issue_key: str, plan_id: str, plan_hash: str, text: str) -> None:
        trail = await self._fetch_trail(issue_key)
        post = PlanPost(at=self._tick(), plan_id=plan_id, plan_hash=plan_hash)
        posts = (*trail.plan_posts, post)
        self._trails[issue_key] = trail.model_copy(update={"plan_posts": posts})
        self._texts[issue_key] = (*self.plan_texts(issue_key), text)
        self._comments[issue_key] = (*self.comments(issue_key), text)

    async def _add_note(self, issue_key: str, marker: str, text: str) -> None:
        trail = await self._fetch_trail(issue_key)
        notes = (*trail.notes, Note(at=self._tick(), marker=marker))
        self._trails[issue_key] = trail.model_copy(update={"notes": notes})
        self._comments[issue_key] = (*self.comments(issue_key), text)

    def _tick(self) -> datetime:
        """The clock of the computer can stand still between two calls, a history cannot."""
        self._last = max(self._now(), self._last + timedelta(microseconds=1))
        return self._last

    # What people do in the ticket system. No interface has these, so no tool can reach them.

    def set_status(self, issue_key: str, status: str, author_id: str) -> None:
        change = StatusChange(at=self._tick(), author_id=author_id, to_status=status)
        ticket, trail = self._tickets[issue_key], self._trails[issue_key]
        changes = (*trail.status_changes, change)
        self._tickets[issue_key] = ticket.model_copy(update={"status": status})
        self._trails[issue_key] = trail.model_copy(update={"status_changes": changes})

    def set_fields(self, issue_key: str, fields: TicketFields) -> None:
        ticket = self._tickets[issue_key]
        self._tickets[issue_key] = ticket.model_copy(update={"fields": fields})

    def plan_texts(self, issue_key: str) -> tuple[str, ...]:
        return self._texts.get(issue_key, ())

    def comments(self, issue_key: str) -> tuple[str, ...]:
        """Everything the server wrote on the ticket, in order."""
        return self._comments.get(issue_key, ())
