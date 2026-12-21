# Copyright 2026 Golam Sarowar Jahan Rifat
# SPDX-License-Identifier: Apache-2.0

"""The runbooks are what the agent will search and cite, so they must agree with the config."""

import re
from pathlib import Path

import pytest

from jml_mcp.adapters.files.yaml_config import load_org_policy, load_role_matrix

ROOT = Path(__file__).resolve().parents[2]
RUNBOOKS = ROOT / "docs" / "runbooks"
TOPICS = ("onboarding", "offboarding", "approvals", "licences", "special-cases")
LANGUAGES = ("de", "en")
ANCHOR = re.compile(r'<a id="([^"]+)"></a>')
LINK = re.compile(r"\]\(([^)#\s]*)(?:#([^)\s]+))?\)")


def text(topic: str, lang: str) -> str:
    return (RUNBOOKS / f"{topic}.{lang}.md").read_text(encoding="utf-8")


def sections(topic: str, lang: str) -> dict[str, str]:
    parts = ANCHOR.split(text(topic, lang))
    return dict(zip(parts[1::2], parts[2::2], strict=True))


@pytest.mark.parametrize("topic", TOPICS)
def test_each_topic_exists_in_both_languages_with_the_same_anchors(topic: str) -> None:
    assert set(sections(topic, "de")) == set(sections(topic, "en"))
    assert sections(topic, "en")


@pytest.mark.parametrize("lang", LANGUAGES)
def test_role_sections_list_exactly_the_configured_groups_and_licence(lang: str) -> None:
    matrix = load_role_matrix(ROOT / "config" / "roles.yaml")
    onboarding = sections("onboarding", lang)
    for key, role in matrix.roles.items():
        if key == "external_contractor":
            continue
        body = onboarding[f"role-{key.replace('_', '-')}"]
        listed = set(re.findall(r"`([^`]+)`", body))
        assert listed == {*role.groups, role.license}, key


@pytest.mark.parametrize("lang", LANGUAGES)
def test_licence_table_matches_the_matrix(lang: str) -> None:
    matrix = load_role_matrix(ROOT / "config" / "roles.yaml")
    body = sections("licences", lang)["licence-matrix"]
    for role in matrix.roles.values():
        assert f"`{role.license}`" in body


@pytest.mark.parametrize("lang", LANGUAGES)
def test_contractor_section_matches_the_matrix(lang: str) -> None:
    contractor = load_role_matrix(ROOT / "config" / "roles.yaml").roles["external_contractor"]
    body = sections("special-cases", lang)["external-contractors"]
    assert all(f"`{group}`" in body for group in contractor.groups)
    assert f"`{contractor.license}`" in body


@pytest.mark.parametrize("lang", LANGUAGES)
def test_hold_period_matches_the_policy(lang: str) -> None:
    days = load_org_policy(ROOT / "config" / "policy.yaml").hold_period_days
    assert f"{days} " in sections("offboarding", lang)["hold-period"]


@pytest.mark.parametrize("lang", LANGUAGES)
def test_the_cutoff_on_the_last_day_matches_the_policy(lang: str) -> None:
    cutoff = load_org_policy(ROOT / "config" / "policy.yaml").leaver_cutoff
    assert f"{cutoff:%H:%M}" in sections("offboarding", lang)["leaver-checklist"]


@pytest.mark.parametrize("lang", LANGUAGES)
def test_the_first_password_is_handed_over_in_person_and_never_written_down(lang: str) -> None:
    """ADR-019. The server never knows the password, so the runbook has to say how it works."""
    body = sections("onboarding", lang)["start-date"].casefold()
    words = {
        "en": ("password", "in person", "first sign-in", "never", "ticket"),
        "de": ("passwort", "persönlich", "ersten anmeldung", "nie", "ticket"),
    }
    assert all(word in body for word in words[lang])


@pytest.mark.parametrize("topic", TOPICS)
@pytest.mark.parametrize("lang", LANGUAGES)
def test_links_and_anchors_resolve(topic: str, lang: str) -> None:
    for target, anchor in LINK.findall(text(topic, lang)):
        name = Path(target).name if target else f"{topic}.{lang}.md"
        file = RUNBOOKS / name
        assert file.exists(), target
        if anchor:
            assert anchor in set(ANCHOR.findall(file.read_text(encoding="utf-8"))), anchor


def test_runbooks_use_no_em_or_en_dashes() -> None:
    dashes = re.compile(f"[{chr(0x2014)}{chr(0x2013)}]")
    for file in RUNBOOKS.glob("*.md"):
        assert not dashes.search(file.read_text(encoding="utf-8")), file.name
