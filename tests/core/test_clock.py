# Copyright 2026 Golam Sarowar Jahan Rifat
# SPDX-License-Identifier: Apache-2.0

"""A time in the config is written HH:MM, and anything else stops the start."""

from datetime import UTC, time

import pytest
import yaml
from pydantic import TypeAdapter, ValidationError

from jml_mcp.core.entities.clock import WallTime

WALL_TIME: TypeAdapter[time] = TypeAdapter(WallTime)


@pytest.mark.parametrize(
    ("text", "wanted"), [("18:00", time(18)), ("00:00", time(0)), ("23:59", time(23, 59))]
)
def test_hours_and_minutes_are_read(text: str, wanted: time) -> None:
    assert WALL_TIME.validate_python(text) == wanted
    assert WALL_TIME.validate_python(wanted) == wanted


def test_a_time_without_quotes_in_yaml_is_refused() -> None:
    """YAML reads 18:00 as the number 1080, which would become 18 minutes past midnight."""
    value = yaml.safe_load("cutoff: 18:00")["cutoff"]
    assert value == 1080
    with pytest.raises(ValidationError, match="HH:MM"):
        WALL_TIME.validate_python(value)


@pytest.mark.parametrize(
    "value", ["24:00", "18:60", "18", "6pm", "18:00Z", "18:00+01:00", " 18:00", "", None, 0, 18.5]
)
def test_anything_else_is_refused(value: object) -> None:
    with pytest.raises(ValidationError, match="HH:MM"):
        WALL_TIME.validate_python(value)


def test_a_time_with_its_own_zone_is_refused() -> None:
    with pytest.raises(ValidationError, match="HH:MM"):
        WALL_TIME.validate_python(time(18, tzinfo=UTC))
