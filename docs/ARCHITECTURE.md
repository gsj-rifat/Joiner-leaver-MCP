# Architecture

Status: design. Only the empty package layout exists. See [HOME.md](HOME.md) for the overview.

## Layers

Dependencies point inward: `adapters`, `tools` and `agent` depend on `core`. `core` depends on nothing else in the project.

```
src/jml_mcp/
  core/
    interfaces/     Abstract base classes (ticket provider, directory provider, LLM client, audit store, retriever, policy engine)
    entities/       Pydantic models (Request, Plan, Step, AuditEvent)
    logic/          Pure functions: policy checks, plan hash, plan validation, allowlists
  adapters/         All I/O: jira/, graph/ (real, dry-run, mock), llm/, store/
  retrieval/        Hybrid runbook search with citations
  tools/            MCP tool layer (read, plan, write). Thin: calls core and interfaces
  agent/            LangGraph graph, nodes, checkpointer wiring
  infrastructure/   Settings, dependency wiring (the only place that picks concrete classes), prompts, logging
  server.py         FastMCP app, inbound auth, tool registration
```

Other top-level folders: `config/` (role matrix), `docs/`, `evals/`, `infra/` (Bicep), `tests/`, `.github/workflows/`.

## Request lifecycle

`Requested -> Planned -> Pending approval -> Approved -> Executing -> Done | Failed | Rolled back`

Agent graph: `fetch_request -> classify -> retrieve_runbook -> plan -> validate -> post_plan_to_jira -> WAIT_FOR_APPROVAL (interrupt) -> execute_steps -> verify -> post_result`.
The run resumes from a persistent checkpoint, so a restart does not lose a pending approval.

## MCP tool surface (planned)

| Tool | Kind | Purpose |
|---|---|---|
| `get_request(issue_key)` | read | Fetch and normalise the Jira request |
| `check_user(upn)` | read | Current state in Entra: exists, enabled, groups, licences |
| `search_runbook(query, k)` | read | Hybrid search over runbooks, with file and section citations |
| `plan_joiner(request)` | plan | Validated plan with steps, risk and reversibility. Stores the plan hash |
| `plan_leaver(request)` | plan | Same for offboarding |
| `execute_step(plan_id, step_id)` | write | Runs one step only if the plan is approved and the hash matches. Idempotent. Honours dry-run |
| `rollback_step(plan_id, step_id)` | write | Undo for reversible steps |
| `get_audit(plan_id)` | read | Full event history |

Tool annotations (`readOnlyHint`, `destructiveHint`, `idempotentHint`) are hints only. Enforcement lives in server code.

## Plan step (sketch)

`{id, kind, target, params, reversible, risk: low|medium|high, depends_on, status}`.
Kinds: `create_user`, `set_usage_location`, `add_group`, `assign_license`, `create_subtask`, `disable_user`,
`revoke_sessions`, `remove_group`, `remove_license`.

> UNKNOWN: final Pydantic field definitions. They are written test-first and then documented in this file.

## Policy engine

The approval, plan-hash and allowlist rules sit behind a `PolicyEngine` interface. The Python version is the reference.
A Rust version is planned as a later stage and must pass the same contract tests. See [DECISIONS.md](DECISIONS.md).

## Related

[SETUP.md](SETUP.md), [THREAT_MODEL.md](THREAT_MODEL.md), [DECISIONS.md](DECISIONS.md)
