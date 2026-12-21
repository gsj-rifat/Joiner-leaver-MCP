# Copyright 2026 Golam Sarowar Jahan Rifat
# SPDX-License-Identifier: Apache-2.0

import re
from datetime import time
from typing import Annotated

from pydantic import BeforeValidator

_HOURS_MINUTES = re.compile(r"([01][0-9]|2[0-3]):[0-5][0-9]")


def _read_wall_time(value: object) -> time:
    """Text only. YAML reads 18:00 without quotes as the number 1080, and Pydantic would take
    that for seconds: 18 minutes past midnight."""
    if isinstance(value, time) and value.tzinfo is None:
        return value
    if isinstance(value, str) and _HOURS_MINUTES.fullmatch(value):
        return time.fromisoformat(value)
    raise ValueError('a time is written as text in the form HH:MM, for example "18:00"')


# A time on the clock on the wall. The zone it belongs to is a setting of its own.
WallTime = Annotated[time, BeforeValidator(_read_wall_time)]
