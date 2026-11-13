# Activity log

Milestones, work in progress and the next step. See [HOME.md](HOME.md) for the overview.

## Next step

Write the Pydantic models (`Request`, `Plan`, `Step`, `AuditEvent`) and the `PolicyEngine` interface with the Python
reference implementation, test first. Cover: approval status, approver on the allowed list, approver is not the
requester, plan hash match, group allowlist, no hard delete.

## Milestones

| Date | Milestone |
|---|---|
| 2026-12-09 | Repository scaffold: package layout, tooling (uv, ruff, mypy, pytest), CI workflow, documentation set |

## Planned order

1. Models and policy engine with unit tests.
2. Synthetic role matrix, runbooks and the eval set (60 to 80 requests, German and English, with adversarial cases).
3. Naive baseline score recorded in the README results table.
4. Jira adapter, server skeleton with read tools, Graph mock and dry-run layers.
5. Plan tools, approval via Jira transition, hybrid runbook search with citations.
6. LangGraph agent with checkpointing and approval pause, tracing, inbound authentication.
7. Real Graph writes against test users, Bicep, deployment.
8. CI eval gate, threat model results, demo.
9. Later: Rust policy engine.

## Work in progress

None.

## Tech debt

None yet.
