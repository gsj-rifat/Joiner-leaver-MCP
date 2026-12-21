# Copyright 2026 Golam Sarowar Jahan Rifat
# SPDX-License-Identifier: Apache-2.0

from typing import Literal

from pydantic import Field

from .base import FrozenModel


class Passage(FrozenModel):
    """One whole runbook section. It explains things to people and never decides anything."""

    citation: str = Field(pattern=r"^[a-z0-9-]+#[a-z0-9-]+$")  # topic#anchor, for both languages
    file: str = Field(min_length=1)
    language: Literal["de", "en"]
    title: str = Field(min_length=1)
    heading: str = Field(min_length=1)
    text: str = Field(min_length=1)


class RunbookAnswer(FrozenModel):
    """Passages, the best match first. Empty if no word of the query is in a runbook."""

    passages: tuple[Passage, ...]
