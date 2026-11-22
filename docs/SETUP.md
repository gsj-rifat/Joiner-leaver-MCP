# Setup

How to run the project locally. See [HOME.md](HOME.md) for the overview.

## Prerequisites

| Tool | Purpose | Check |
|---|---|---|
| [uv](https://docs.astral.sh/uv/) | Python version, dependencies, lockfile | `uv --version` |
| Python 3.12 | Installed automatically by uv | `uv run python --version` |
| Git | Source control | `git --version` |
| Rust (later stage) | Optional policy engine | `rustc --version` |

## Local setup

```
uv sync
```

## Verify

```
uv run pytest
uv run ruff check .
uv run ruff format --check .
uv run mypy
```

All four must pass.

## Environment variables

Copy `.env.example` to `.env`. Never commit `.env`.

| Variable | Purpose | Default | Where used |
|---|---|---|---|
| `DRY_RUN` | When `true`, no write reaches Entra ID | `true` | `infrastructure/config.py` (not written yet) |

Variables for Jira, Microsoft Graph, the LLM provider and tracing are added together with the code that reads them.

## External services

Not configured yet. Each is set up only when the matching step needs it. See [DECISIONS.md](DECISIONS.md).

| Service | Role | Status |
|---|---|---|
| Jira Cloud | Requests, approvals, audit comments | Not set up |
| Microsoft Entra ID and Graph | Identity backend (test tenant, test users only) | Not set up |
| Google Gemini API | Planning step (ADR-008) | Chosen, key not configured |
| Langfuse | Tracing and cost per request | Not set up |
| Azure (Container Apps, Key Vault) | Hosting | Not set up |

> UNKNOWN: setup steps, variable names and verify commands for each service. They are written when each service is added.

## Common errors

None recorded yet.

## Related

[ARCHITECTURE.md](ARCHITECTURE.md), [ACTIVITY_LOG.md](ACTIVITY_LOG.md)
