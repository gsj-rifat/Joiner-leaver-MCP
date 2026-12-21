# Copyright 2026 Golam Sarowar Jahan Rifat
# SPDX-License-Identifier: Apache-2.0

"""Cuts a runbook into the sections that can be cited."""

import re
from collections import Counter
from collections.abc import Sequence
from typing import Literal, cast

from jml_mcp.core.entities.runbook import Passage
from jml_mcp.core.logic.settings_builder import ConfigError

_NAME = re.compile(r"([a-z0-9-]+)\.(de|en)\.md")
_ANCHOR = re.compile(r'^<a id="([a-z0-9-]+)"></a>$', re.MULTILINE)
_TITLE = re.compile(r"\A# (.+)")
_HEADING = re.compile(r"\A\s*## (.+)")


def split_runbook(name: str, text: str) -> list[Passage]:
    """One passage per anchor, up to the next one. The intro before the first is left out."""
    named = _NAME.fullmatch(name)
    if named is None:
        raise ConfigError(f"the runbook name {name!r} is not topic.de.md or topic.en.md")
    title = _TITLE.match(text)
    parts = _ANCHOR.split(text)
    if title is None or len(parts) < 3:
        raise ConfigError(f"the runbook {name} needs a title and at least one anchor")
    topic, language = named.group(1), cast(Literal["de", "en"], named.group(2))
    passages = []
    for anchor, body in zip(parts[1::2], parts[2::2], strict=True):
        heading = _HEADING.match(body)
        content = body[heading.end() :].strip() if heading else ""
        if heading is None or not content:
            raise ConfigError(f"the section {anchor} of {name} needs a heading and a text")
        passages.append(
            Passage(
                citation=f"{topic}#{anchor}",
                file=name,
                language=language,
                title=title.group(1).strip(),
                heading=heading.group(1).strip(),
                text=content,
            )
        )
    return passages


def check_runbooks(passages: Sequence[Passage]) -> None:
    """A citation means the same section in both languages, so each has to exist once in each."""
    if not passages:
        raise ConfigError("no runbooks were found")
    count = Counter((passage.citation, passage.language) for passage in passages)
    citations = {passage.citation for passage in passages}
    wrong = sorted(c for c in citations if (count[c, "de"], count[c, "en"]) != (1, 1))
    if wrong:
        raise ConfigError(f"these sections are not exactly once in each language: {wrong}")
