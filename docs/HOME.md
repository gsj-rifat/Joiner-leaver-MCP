# jml-mcp: Home

## At a glance

`jml-mcp` is a local MCP server for employee onboarding (joiners) and offboarding (leavers).
It builds plans from ticket fields and directory lookups. A client can request a step, but only
the server decides whether the ticket authorises it. The demo uses synthetic people and systems.

From the repository root, run `uv sync --locked` and then `uv run python -m jml_mcp`.
The stack is Python 3.12, FastMCP, Pydantic and optional SQLite. No account or model key needed.
Use `http://127.0.0.1:8000/mcp` locally only. There is no client authentication.

## Where to start

| Goal | Read |
|---|---|
| Understand the product and see a plan | [README](../README.md) |
| Run the demo or fix a startup error | [Setup](SETUP.md) |
| Connect a client and try the nine tools | [MCP reference](MCP_REFERENCE.md) |
| Understand approval, timing and dependencies | [Architecture](ARCHITECTURE.md) |
| Review safeguards and limitations | [Threat model](THREAT_MODEL.md) and [security reporting](../SECURITY.md) |
| Investigate a step or restore SQLite | [Operations](OPERATIONS.md) |
| Reproduce scores and understand the CI gate | [Evaluation](EVALUATION.md) |
| Understand a trade-off or find outstanding work | [Decision log](DECISIONS.md) and [activity log](ACTIVITY_LOG.md#tech-debt) |

## Status and roadmap

- **Working locally:** ticket and account reads, bilingual runbook search, planning, posting,
  approval checks, one-step execution and audit history. Memory is the default. `DATABASE_PATH`
  persists plans, step states and events, not the fake ticket history or directory.
- **Simulated:** Jira and Entra ID. The running demo can post a plan but cannot grant approval.
  Tests play the human approver. A joiner account starts disabled. Leaver cutoffs restrict
  eligibility; no background job runs steps.
- **Next:** a [proposed LangGraph workflow](ARCHITECTURE.md#proposed-agent-workflow) with a
  limited text check, approval pauses and separate checkpoints. No agent is implemented or measured.
- **Later:** authenticated clients, rate limits, real Jira and Microsoft Graph adapters, verification,
  result comments, rollback, tracing and hosting. See [deployment prerequisites](OPERATIONS.md#before-any-hosted-deployment).

Password resets, general ticket triage, a separate approval UI and multi-tenant use are out of scope.

## Safety in short

- Dry run is the default. It still stores plans and audit events and can post simulated ticket comments.
- A write step runs only if the ticket is Approved, the approver is allowed and is not the requester, and the approval
  matches the plan's ID, its content and the current request form.
- Groups come from an allowlist. Admin roles are never assignable. Users are never hard-deleted.
- Ticket text is treated as data, never as instructions. The server does not trust the agent.

Full list and status: [THREAT_MODEL.md](THREAT_MODEL.md).

## Code map

| Location | Responsibility |
|---|---|
| [Server](../src/jml_mcp/server.py) and [execution registration](../src/jml_mcp/server_execution.py) | MCP tool definitions |
| [Tools](../src/jml_mcp/tools/) | Coordinate reads, planning, approvals and execution |
| [Core](../src/jml_mcp/core/) | Data contracts, interfaces and pure policy logic |
| [Adapters](../src/jml_mcp/adapters/) | Ticket and directory fakes, file loading, Gemini and storage |
| [Infrastructure](../src/jml_mcp/infrastructure/) | Settings and dependency wiring |
| [Configuration](../config/) | Company policy, roles and demo fixtures |
| [Retrieval](../src/jml_mcp/retrieval/) and [runbooks](runbooks/) | Keyword search and bilingual source material |
| [Evals](../evals/) and [tests](../tests/) | Synthetic cases, scoring, contract and integration tests |

## Documentation map: when you change code

| Tier | Update | When |
|---|---|---|
| 0. Overview | This page and, for public claims, the README | Capability, roadmap or navigation changes |
| 1. Constraints | `THREAT_MODEL.md` and affected runbooks in both languages | Safety rules, limitations or operating policy change |
| 2. Structure | `ARCHITECTURE.md` | Layers, data flow or lifecycle change |
| 3. Operations | `SETUP.md`, `.env.example`, `OPERATIONS.md` | Settings, dependencies, failure handling or recovery change |
| 4. Reference | `MCP_REFERENCE.md`, `EVALUATION.md` | Tool contracts, examples, scoring or measurements change |
| 5. Decisions | `DECISIONS.md` | Record a significant choice and link superseded decisions |
| History | `ACTIVITY_LOG.md` | Append milestones and maintain open work |

Run `uv run pytest tests/docs` for guide links, settings, MCP examples and runbook checks.
After editing searchable runbooks, [remeasure retrieval](EVALUATION.md#runbook-search).

## Recent changes

- Approvals now cover one plan and the current request form. Repeated planning is safe (ADR-022).
- Added runnable tool examples, local recovery steps and an evaluation guide.
- Added optional SQLite persistence and recovery of interrupted steps (ADR-021).
- Added one-step execution, audit history and the leaver cutoff (ADR-018 and ADR-020).

[Full milestone history](ACTIVITY_LOG.md#milestones)
