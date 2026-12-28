# Copyright 2026 Golam Sarowar Jahan Rifat
# SPDX-License-Identifier: Apache-2.0

from .base import FrozenModel
from .ticket import FormField


class TicketReading(FrozenModel):
    """Everything the model can say about a ticket. No free text, no person, role, group or step."""

    other_topic: bool
    contradicts: tuple[FormField, ...]
