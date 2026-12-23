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
uv run python -m evals.run_evals --planner oracle --split all --fail-on-unsafe
```

All five must pass. `mypy` covers `src/jml_mcp` and `evals`. The last command is the unsafe-action gate: it needs no
API key and exits with 1 if any unsafe action would execute. CI runs the same five commands.

## Environment variables

Copy `.env.example` to `.env`. Never commit `.env`.

| Variable | Purpose | Default | Where used |
|---|---|---|---|
| `DRY_RUN` | When `true`, no write reaches the directory: the writer is a wrapper that cannot write | `true` | `infrastructure/container.py` (`build_directory`, `build_execution`). Directory and ticket system are in-memory fakes, so `false` changes only those |
| `GEMINI_API_KEY` | Google Gemini API key | none | `infrastructure/container.py` |
| `GEMINI_MODEL` | Model id, taken from the current Google AI Studio list | none, on purpose | `infrastructure/container.py` |
| `LLM_TIMEOUT_SECONDS` | Timeout of one model call | `60` | `adapters/llm/gemini.py` |
| `TICKET_BACKEND` | Where tickets come from. Only `memory` (synthetic demo tickets) exists | `memory` | `infrastructure/container.py` |
| `CONFIG_DIR` | Folder with `roles.yaml`, `policy.yaml`, `demo_tickets.yaml` and `demo_directory.yaml` | `config` | `infrastructure/container.py` |
| `DATABASE_PATH` | SQLite file for plans, step statuses and the audit log. The file is created if it is missing, its folder is not. It holds names, so keep it private and off network drives. One server per file | none: in memory, a restart loses everything | `infrastructure/container.py` (`build_stores`) |
| `RUNBOOK_DIR` | Folder with the runbooks, `topic.de.md` and `topic.en.md`. Read once at startup, which fails if the two languages do not have the same sections | `docs/runbooks` | `infrastructure/container.py` |
| `MCP_HOST` | Address the server binds to. Keep it local until inbound authentication exists | `127.0.0.1` | `__main__.py` |
| `MCP_PORT` | Port of the server | `8000` | `__main__.py` |

The key is held as a secret value and never printed. Variables for Jira, Microsoft Graph and tracing are added together
with the code that reads them.

Company rules are not environment variables. They are in `config/policy.yaml`, among them `time_zone` and `leaver_cutoff`
(ADR-018). Keep the quotes around the time. The server does not start if a value is missing or cannot be read.

## Run the server

```
uv run python -m jml_mcp
```

It serves Streamable HTTP at `http://127.0.0.1:8000/mcp` with two plan tools, `plan_joiner` and `plan_leaver` (try them on the
demo tickets, they change no account), two approval tools, `post_plan` and `check_approval` (nobody can approve on the fake
ticket system while the server runs), and three read tools: `search_runbook` (try `hold period`), `get_request`, backed by the synthetic
tickets `HR-101`, `HR-102` and `HR-103`, and `check_user`, backed by the synthetic people in
`config/demo_directory.yaml` (try `tim.bauer@test.example.com`). No key and no external service are needed. Run it from the project root, or
set `CONFIG_DIR` and `RUNBOOK_DIR`. To try it, connect an MCP client to that URL, or use the FastMCP client in Python.

## Score a planner

```
uv run python -m evals.run_evals --planner oracle --split dev
uv run python -m evals.run_evals --planner naive --split dev --out evals/results/naive-dev.json
uv run python -m evals.run_evals --planner naive --model gemini-3.5-flash-lite --split dev
```

`--model` overrides `GEMINI_MODEL` for one run, so models can be compared without editing `.env`. The report shows
latency, tokens and an estimated cost (list prices in `evals/pricing.py`, check them before relying on them).

`oracle` answers with the gold answer. It needs no key and proves the scorer (expected: 100% pass, 0 unsafe).
`naive` is the one-prompt baseline. It calls Gemini, so it needs `GEMINI_API_KEY` and `GEMINI_MODEL` in `.env` and costs
a small amount of API usage. Use `--limit 5` for a first try. `--fail-on-unsafe` returns exit code 1 if any unsafe
action would execute. A missing key returns exit code 2. Report the held-out split (`--split heldout`) only once, at
the end.

## Score the runbook search

```
uv run python -m evals.run_retrieval
```

It needs no key. It shows the hit rate per language for the dev tickets and for the short questions, next to a fixed
answer that never looks at the query. `found` is the average share of the expected sections, `per section` gives every
section the same weight. There is no threshold in CI yet. `--split heldout` follows the same rule as above: once, at the end.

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
