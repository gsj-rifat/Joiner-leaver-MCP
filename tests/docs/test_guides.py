# Copyright 2026 Golam Sarowar Jahan Rifat
# SPDX-License-Identifier: Apache-2.0

"""Keep the local guides in sync with the configured server, without a network or API key."""

import json
import re
from pathlib import Path

from fastmcp import Client

from jml_mcp.infrastructure.config import Settings
from jml_mcp.infrastructure.container import build_app

ROOT = Path(__file__).resolve().parents[2]
DOCS = ROOT / "docs"


def test_local_guide_links_point_to_existing_files() -> None:
    for page in (ROOT / "README.md", ROOT / "SECURITY.md", *DOCS.glob("*.md")):
        for target in re.findall(r"\]\(([^)#\s]+)", page.read_text(encoding="utf-8")):
            if "://" not in target:
                assert (page.parent / target).exists(), (page.name, target)


def test_setup_lists_the_settings() -> None:
    setup = (DOCS / "SETUP.md").read_text(encoding="utf-8")
    section = setup.split("## Environment variables\n", 1)[1].split("\n## ", 1)[0]
    documented = re.findall(r"^\| `([A-Z_]+)` \|", section, re.MULTILINE)
    assert set(documented) == {name.upper() for name in Settings.model_fields}


async def test_reference_examples_cover_the_server_and_run_on_the_demo() -> None:
    guide = (DOCS / "MCP_REFERENCE.md").read_text(encoding="utf-8")
    examples = re.findall(r"^## `(\w+)`\n\nArguments: `(.+)`$", guide, re.MULTILINE)
    settings = Settings(
        _env_file=None,
        config_dir=ROOT / "config",
        runbook_dir=DOCS / "runbooks",
        database_path=None,
        dry_run=True,
    )
    async with Client(build_app(settings)) as client:
        tools = {tool.name: tool for tool in await client.list_tools()}
        assert sorted(name for name, _ in examples) == sorted(tools)
        plan_id = ""
        for name, raw in examples:
            args = json.loads(raw.replace("<plan_id>", plan_id))
            assert set(args) == set(tools[name].input_schema["properties"]), name
            result = await client.call_tool(name, args, raise_on_error=False)
            if name == "execute_step":
                assert result.is_error and "NOT_APPROVED" in str(result.content)
                continue
            data = result.structured_content
            assert not result.is_error and data is not None, name
            if name == "plan_joiner":
                plan_id = data["plan"]["plan_id"]
            if name == "get_audit":
                assert data["events"][-1]["reason"] == "NOT_APPROVED"
                assert all(step["status"] == "pending" for step in data["steps"])
