# Copyright 2026 Golam Sarowar Jahan Rifat
# SPDX-License-Identifier: Apache-2.0

from pathlib import Path

import pytest
from fastmcp import Client
from pydantic import SecretStr

from jml_mcp.core.logic.settings_builder import ConfigError
from jml_mcp.infrastructure.config import Settings
from jml_mcp.infrastructure.container import build_app, build_llm_client

ROOT = Path(__file__).resolve().parents[2]
DIRS = {"CONFIG_DIR": str(ROOT / "config"), "RUNBOOK_DIR": str(ROOT / "docs" / "runbooks")}


def make(**env: str) -> Settings:
    return Settings(_env_file=None, **env)  # type: ignore[arg-type]


def test_defaults_are_safe_and_empty(monkeypatch: pytest.MonkeyPatch) -> None:
    for name in ("DRY_RUN", "GEMINI_API_KEY", "GEMINI_MODEL"):
        monkeypatch.delenv(name, raising=False)
    settings = make()
    assert settings.dry_run is True
    assert settings.gemini_api_key is None
    assert settings.gemini_model is None


def test_environment_overrides_defaults(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("DRY_RUN", "false")
    monkeypatch.setenv("GEMINI_MODEL", "some-model")
    settings = make()
    assert settings.dry_run is False
    assert settings.gemini_model == "some-model"


def test_the_api_key_is_never_shown_in_repr_or_str(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("GEMINI_API_KEY", "super-secret-value")
    settings = make()
    assert "super-secret-value" not in repr(settings)
    assert "super-secret-value" not in str(settings)
    assert settings.gemini_api_key is not None
    assert settings.gemini_api_key.get_secret_value() == "super-secret-value"


@pytest.mark.parametrize(
    ("key", "model"),
    [(None, "m"), ("k", None), (None, None)],
    ids=["no-key", "no-model", "neither"],
)
def test_building_the_llm_client_needs_key_and_model(key: str | None, model: str | None) -> None:
    secret = SecretStr(key) if key else None
    settings = Settings.model_construct(gemini_api_key=secret, gemini_model=model)
    with pytest.raises(ConfigError, match="GEMINI"):
        build_llm_client(settings)


def test_a_configured_client_is_built_without_network_access(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("GEMINI_API_KEY", "k")
    monkeypatch.setenv("GEMINI_MODEL", "some-model")
    assert build_llm_client(make()).__class__.__name__ == "GeminiClient"


def test_server_settings_default_to_local_and_in_memory() -> None:
    settings = make()
    assert (settings.ticket_backend, settings.mcp_host, settings.mcp_port) == (
        "memory",
        "127.0.0.1",
        8000,
    )


async def test_the_wired_app_serves_the_demo_tickets() -> None:
    app = build_app(make(**DIRS))
    async with Client(app) as client:
        result = await client.call_tool("get_request", {"issue_key": "HR-101"})
    assert result.structured_content is not None
    assert result.structured_content["reporter_id"] == "acc-keller"


@pytest.mark.parametrize(
    ("tool", "key", "upn"),
    [("plan_joiner", "HR-101", "lena.wagner"), ("plan_leaver", "HR-102", "felix.neumann")],
)
async def test_the_wired_app_plans_the_demo_tickets(tool: str, key: str, upn: str) -> None:
    app = build_app(make(**DIRS))
    async with Client(app) as client:
        result = await client.call_tool(tool, {"issue_key": key})
    assert result.structured_content is not None
    assert result.structured_content["questions"] == []
    assert result.structured_content["plan"]["steps"][0]["target"] == f"{upn}@test.example.com"


async def test_the_wired_app_posts_a_plan_that_then_waits_for_a_person() -> None:
    """Shows that the plan tools and the approval tools share one store and one ticket system."""
    app = build_app(make(**DIRS))
    async with Client(app) as client:
        planned = await client.call_tool("plan_leaver", {"issue_key": "HR-102"})
        assert planned.structured_content is not None
        plan_id = {"plan_id": planned.structured_content["plan"]["plan_id"]}
        posted = await client.call_tool("post_plan", plan_id)
        checked = await client.call_tool("check_approval", plan_id)
    assert posted.structured_content is not None and checked.structured_content is not None
    assert posted.structured_content["issue_key"] == "HR-102"
    assert checked.structured_content["approved"] is False
    assert checked.structured_content["reasons"][0]["code"] == "NOT_APPROVED"


async def test_the_wired_app_reads_the_demo_directory() -> None:
    app = build_app(make(**DIRS))
    async with Client(app) as client:
        result = await client.call_tool("check_user", {"upn": "tim.bauer@test.example.com"})
    assert result.structured_content is not None
    assert result.structured_content["account"]["groups"] == ["GRP-Contractors"]


async def test_the_wired_app_searches_the_runbooks() -> None:
    async with Client(build_app(make(**DIRS))) as client:
        result = await client.call_tool("search_runbook", {"query": "Karenzzeit", "k": 1})
    assert result.structured_content is not None
    assert result.structured_content["passages"][0]["citation"] == "offboarding#hold-period"


def test_a_wrong_runbook_folder_stops_the_start(tmp_path: Path) -> None:
    with pytest.raises(ConfigError, match="no runbooks"):
        build_app(make(**(DIRS | {"RUNBOOK_DIR": str(tmp_path)})))
