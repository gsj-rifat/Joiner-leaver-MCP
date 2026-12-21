# Copyright 2026 Golam Sarowar Jahan Rifat
# SPDX-License-Identifier: Apache-2.0

"""A runbook is split at its anchors, and both languages must have the same ones."""

import pytest

from jml_mcp.core.logic.runbook_sections import check_runbooks, split_runbook
from jml_mcp.core.logic.settings_builder import ConfigError

TEXT = """# Onboarding runbook

Intro that nobody has to find.

<a id="checklist"></a>
## Onboarding checklist

1. First.

Closing line.

<a id="start-date"></a>
## Start date

The account stays disabled.
"""


def test_each_anchor_becomes_one_whole_section_with_its_citation() -> None:
    first, second = split_runbook("onboarding.en.md", TEXT)
    assert (first.citation, first.file, first.language) == (
        "onboarding#checklist",
        "onboarding.en.md",
        "en",
    )
    assert first.title == "Onboarding runbook"
    assert first.heading == "Onboarding checklist"
    assert first.text == "1. First.\n\nClosing line."
    assert second.citation == "onboarding#start-date"
    assert "Intro" not in first.text + second.text


@pytest.mark.parametrize("name", ["onboarding.md", "onboarding.fr.md", "README.md", "a b.en.md"])
def test_a_file_that_is_not_topic_and_language_is_refused(name: str) -> None:
    with pytest.raises(ConfigError, match="name"):
        split_runbook(name, TEXT)


@pytest.mark.parametrize(
    "text",
    [
        "# Title\n\nNo anchor at all.\n",
        'No title\n\n<a id="x"></a>\n## Heading\n\nText\n',
        '# Title\n\n<a id="x"></a>\nNo heading here\n',
        '# Title\n\n<a id="x"></a>\n## Heading\n',
    ],
    ids=["no-anchor", "no-title", "no-heading", "no-text"],
)
def test_a_runbook_that_cannot_be_cited_is_refused(text: str) -> None:
    with pytest.raises(ConfigError):
        split_runbook("onboarding.en.md", text)


def test_the_same_anchors_in_both_languages_are_accepted() -> None:
    check_runbooks([*split_runbook("a.en.md", TEXT), *split_runbook("a.de.md", TEXT)])


def test_a_section_missing_in_one_language_is_refused() -> None:
    german = split_runbook("a.de.md", TEXT)[:1]
    with pytest.raises(ConfigError, match="a#start-date"):
        check_runbooks([*split_runbook("a.en.md", TEXT), *german])


def test_an_anchor_used_twice_is_refused() -> None:
    twice = TEXT.replace("start-date", "checklist")
    sections = [*split_runbook("a.en.md", twice), *split_runbook("a.de.md", twice)]
    with pytest.raises(ConfigError, match="a#checklist"):
        check_runbooks(sections)


def test_no_runbooks_at_all_is_refused() -> None:
    with pytest.raises(ConfigError, match="no runbooks"):
        check_runbooks([])
