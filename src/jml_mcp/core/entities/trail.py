# Copyright 2026 Golam Sarowar Jahan Rifat
# SPDX-License-Identifier: Apache-2.0

from datetime import datetime

from pydantic import Field

from .base import FrozenModel


class StatusChange(FrozenModel):
    """One move of the ticket, from its history: who moved it, when, and to which status."""

    at: datetime
    author_id: str = Field(min_length=1)
    to_status: str = Field(min_length=1)


class PlanPost(FrozenModel):
    """A plan this server showed on the ticket. Nobody else can create one."""

    at: datetime
    plan_id: str = Field(min_length=1)
    plan_hash: str = Field(min_length=1)


class Note(FrozenModel):
    """A comment of this server that is no plan. The marker names its content."""

    at: datetime
    marker: str = Field(min_length=1)


class TicketTrail(FrozenModel):
    """What this server wrote on a ticket, and its status changes. Only plans and status changes
    decide about an approval. The order of the lists is not relied on, only the times are."""

    status_changes: tuple[StatusChange, ...] = ()
    plan_posts: tuple[PlanPost, ...] = ()
    notes: tuple[Note, ...] = ()
