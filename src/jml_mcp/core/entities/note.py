# Copyright 2026 Golam Sarowar Jahan Rifat
# SPDX-License-Identifier: Apache-2.0

from pydantic import Field

from .base import FrozenModel
from .subject import QuestionCode


class PostedNote(FrozenModel):
    """A comment of the server that is no plan: questions, or the result of a plan."""

    issue_key: str = Field(min_length=1)
    already_posted: bool
    questions: tuple[QuestionCode, ...] = ()  # what the server itself had to ask about the form
