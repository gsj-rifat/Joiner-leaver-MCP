# Copyright 2026 Golam Sarowar Jahan Rifat
# SPDX-License-Identifier: Apache-2.0

import pytest

from jml_mcp.core.entities.subject import QuestionCode
from jml_mcp.core.logic.questions import ask


@pytest.mark.parametrize("code", list(QuestionCode))
def test_every_code_has_a_full_sentence_to_post(code: QuestionCode) -> None:
    question = ask(code)
    assert question.code is code
    assert question.text[0].isupper() and question.text[-1] in ".?"


def test_a_question_never_holds_an_account_name() -> None:
    """Everyone who sees the ticket reads it, so candidates are not listed."""
    assert not [code for code in QuestionCode if "@" in ask(code).text]
