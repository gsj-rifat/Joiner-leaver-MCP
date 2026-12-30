# Setup

Run all commands from the repository root. The demo uses synthetic data. It needs no API key,
cloud account or `.env` file. See [HOME.md](HOME.md) for the overview.

## Prerequisites

| Tool | Purpose | Check |
|---|---|---|
| [uv](https://docs.astral.sh/uv/) | Python version, dependencies, lockfile | `uv --version` |
| Python 3.12 | Installed automatically by uv | `uv run python --version` |
| Git | Source control | `git --version` |

## Local setup

```
uv sync --locked
```

This installs the server, the agent and the development tools. The server alone runs without LangGraph:
`uv sync --locked --no-default-groups`.

## Verify

```
uv run pytest
uv run ruff check .
uv run ruff format --check .
uv run mypy
uv run python -m evals.run_evals --planner oracle --split all --fail-on-unsafe
```

All five must pass. `mypy` covers `src/jml_mcp` and `evals`. The last command is the unsafe-action gate: it needs no
API key and exits with 1 if any unsafe action would execute. CI runs the same five commands.

## Environment variables

For overrides, copy [`.env.example`](../.env.example) to `.env` in the project root. Never commit
`.env`. Environment variables take precedence over that file. Restart after changing settings.

| Variable | Purpose | Default | Where used |
|---|---|---|---|
| `DRY_RUN` | Simulate directory and sub-task changes. Plans, demo plan comments and audit events can still be written | `true` | `infrastructure/container.py` (`build_directory`, `build_execution`). With `false` the directory and ticket system are still fakes |
| `GEMINI_API_KEY` | Google Gemini API key | none | `infrastructure/container.py` |
| `GEMINI_MODEL` | Model id, taken from the current Google AI Studio list | none, on purpose | `infrastructure/container.py` |
| `LLM_TIMEOUT_SECONDS` | Timeout of one model call | `60` | `adapters/llm/gemini.py` |
| `TICKET_BACKEND` | Where tickets come from. Only `memory` (synthetic demo tickets) exists | `memory` | `infrastructure/container.py` |
| `CONFIG_DIR` | Folder with `roles.yaml`, `policy.yaml`, `demo_tickets.yaml` and `demo_directory.yaml` | `config` | `infrastructure/container.py` |
| `DATABASE_PATH` | Private local SQLite file, one server per file. The folder must exist. Prefer an absolute path outside the checkout. Omit the setting for memory mode | none: plans, statuses and audit are in memory | `infrastructure/container.py` (`build_stores`) |
| `RUNBOOK_DIR` | Folder with the runbooks, `topic.de.md` and `topic.en.md`. Read once at startup, which fails if the two languages do not have the same sections | `docs/runbooks` | `infrastructure/container.py` |
| `MCP_HOST` | Address the server binds to. Keep it local until inbound authentication exists | `127.0.0.1` | `__main__.py` |
| `MCP_PORT` | Port of the server | `8000` | `__main__.py` |

The key is held as a secret value and never printed. Variables for Jira, Microsoft Graph and tracing are added together
with the code that reads them.

Company rules are not environment variables. They are in `config/policy.yaml`, among them `time_zone` and `leaver_cutoff`
(ADR-018). Keep the quotes around the time. The server does not start if a value is missing or cannot be read.

## Watch the agent

```
uv run python -m jml_mcp.demo
uv run python -m jml_mcp.demo --write
```

The demo needs no running server, key or network. It plays two invented requests with the real agent and
server code. The model is a script, and so are the requester and the approver. The first command is a dry
run. `--write` changes the invented directory in memory. The checkpoint file is temporary.

To measure the agent with a real model, see [Evaluation](EVALUATION.md#run-it-again). There is no command
yet that runs it against a running server.

## Run the server

```
uv run python -m jml_mcp
```

The server listens at `http://127.0.0.1:8000/mcp` over Streamable HTTP. **Keep it on loopback.**
There is no inbound authentication. Connect an MCP client, not a browser expecting a web page.

### First request

1. List the eleven tools. Read `get_request` with `{"issue_key":"HR-101"}`. Expect an open joiner ticket.
2. Call `plan_joiner` with the same arguments. Copy `plan.plan_id` from the seven-step plan.
3. Pass `{"plan_id":"<plan_id>"}` with that ID to `post_plan`, then `check_approval`.
   Expect `approved: false`. This is the normal stopping point. The demo has no approval screen.
4. Use `get_audit` with the same ID to inspect the pending steps. For a controlled refusal from
   `execute_step`, follow the [MCP examples](MCP_REFERENCE.md). The tests simulate a human approval.

Other examples: `plan_leaver` on `HR-102`, `plan_joiner` on `HR-103` (untrusted instructions in the
description), `check_user` on `tim.bauer@test.example.com` and `search_runbook` for `hold period`.

For the persistence smoke test, backup and recovery, see [Operations](OPERATIONS.md).
For local scoring, optional paid runs and the held-out split, see [Evaluation](EVALUATION.md).

## Common errors

| Symptom | Check first |
|---|---|
| Connection refused or address in use | Confirm the process is running and the client's port matches `MCP_PORT`. Use a free local port and the `/mcp` path. |
| Missing policy, ticket files or runbooks | Start in the repository root, or set absolute `CONFIG_DIR` and `RUNBOOK_DIR` paths. Keep both languages and matching section IDs. |
| `DATABASE_PATH` cannot be opened | Check the parent folder and permissions. Supply a filename, not a directory. |
| Database used by another server | Stop the other process cleanly or use a separate demo file. Do not delete the journal. |
| Database damaged, wrong schema or unknown version | Stop and preserve the file. Follow [restore steps](OPERATIONS.md#back-up-and-restore-sqlite). |
| `plan not found` after restart | Check the exact ID and absolute database path. In-memory plans do not survive a restart. |
| `NOT_APPROVED` after restart | The demo ticket system is in memory even with SQLite. A stored plan is not an approval. |
| `FORM_CHANGED` | The request form was edited after planning. Follow [these steps](OPERATIONS.md#the-request-form-changed-after-the-approval). |
| `PLAN_SUPERSEDED` | A newer plan exists for the ticket. Plan again and post the plan that is returned. |
| A plan from an older version cannot be read | Plans saved before ADR-022 have no form hash. Plan the ticket again. |
| `TICKET_APPROVED` | The ticket was approved for another plan or before there was one. A person moves it out of Approved, then post the plan. |
| `No module named langgraph` | Installed without the agent group. Run `uv sync --locked`. |
| `TOO_EARLY` | Check `not_before` against Berlin time. Nothing runs automatically when that time arrives. |
| Missing Gemini configuration | Use the offline oracle for verification. Only the optional model run needs credentials. |

## External services

None is required for the local server. There is no supported live Jira or Graph configuration yet.

| Service | Role | Status |
|---|---|---|
| Jira Cloud | Requests, approvals, audit comments | Not set up |
| Microsoft Entra ID and Graph | Identity backend (test tenant, test users only) | Not set up |
| Google Gemini API | Optional, to measure the agent or the naive prompt (ADR-008) | Implemented, requires personal configuration and incurs usage charges |
| Langfuse | Tracing and cost per request | Not set up |
| Azure (Container Apps, Key Vault) | Hosting | Not set up |

Provider-specific setup and verification for planned integrations belong here when those adapters exist.

## Related

[ARCHITECTURE.md](ARCHITECTURE.md), [ACTIVITY_LOG.md](ACTIVITY_LOG.md)
