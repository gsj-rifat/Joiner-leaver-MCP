# Copyright 2026 Golam Sarowar Jahan Rifat
# SPDX-License-Identifier: Apache-2.0

from pathlib import Path

import pytest

from jml_mcp.adapters.files.runbooks import load_runbooks
from jml_mcp.core.logic.settings_builder import ConfigError

RUNBOOKS = Path(__file__).resolve().parents[2] / "docs" / "runbooks"
SECTION = '# T\n\n<a id="x"></a>\n## H\n\nText\n'


def test_the_real_runbooks_load_in_both_languages() -> None:
    passages = load_runbooks(RUNBOOKS)
    by_language = {
        lang: {p.citation for p in passages if p.language == lang} for lang in ("de", "en")
    }
    assert by_language["de"] == by_language["en"]
    assert len(by_language["en"]) == 18


def test_a_missing_or_empty_folder_stops_the_start(tmp_path: Path) -> None:
    for folder in (tmp_path, tmp_path / "nowhere"):
        with pytest.raises(ConfigError, match="no runbooks"):
            load_runbooks(folder)


def test_a_runbook_without_its_translation_stops_the_start(tmp_path: Path) -> None:
    (tmp_path / "a.en.md").write_text(SECTION, "utf-8")
    with pytest.raises(ConfigError, match="a#x"):
        load_runbooks(tmp_path)
    (tmp_path / "a.de.md").write_text(SECTION, "utf-8")
    assert len(load_runbooks(tmp_path)) == 2
