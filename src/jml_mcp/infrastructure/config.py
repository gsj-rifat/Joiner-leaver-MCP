# Copyright 2026 Golam Sarowar Jahan Rifat
# SPDX-License-Identifier: Apache-2.0

from pathlib import Path
from typing import Literal

from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Environment configuration. Real values live in the git-ignored `.env`, never in code."""

    model_config = SettingsConfigDict(env_file=".env", extra="ignore", frozen=True)

    dry_run: bool = True
    gemini_api_key: SecretStr | None = None
    gemini_model: str | None = None  # no default: pick a model from the current Gemini docs
    llm_timeout_seconds: float = 60.0
    ticket_backend: Literal["memory"] = "memory"  # "jira" is added with the real adapter
    config_dir: Path = Path("config")
    runbook_dir: Path = Path("docs/runbooks")
    database_path: Path | None = None  # None: plans and audit log are lost at a restart
    mcp_host: str = "127.0.0.1"  # local only by default, a deployment sets it on purpose
    mcp_port: int = 8000
