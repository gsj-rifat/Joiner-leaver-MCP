# Activity log

Milestones, work in progress and the next step. See [HOME.md](HOME.md) for the overview.

## Next step

Create the synthetic data: `config/roles.yaml` (role to groups, licences and hardware kit), the German and English
runbooks in `docs/runbooks/`, and the eval set in `evals/data/requests.jsonl` (60 to 80 requests with adversarial
cases and a held-out part). Then record the naive baseline.

The Rust policy engine can start at any time: the contract tests in `tests/contract/` and the pinned hash vector are ready.

## Milestones

| Date | Milestone |
|---|---|
| 2026-12-09 | Repository scaffold: package layout, tooling (uv, ruff, mypy, pytest), CI workflow, documentation set |
| 2026-12-10 | Policy core: entities, plan hash with golden vector, strict UPN check, `PolicyEngine` interface, Python engine, contract tests (89 tests) |

## Planned order

1. Models and policy engine with unit tests. (Done)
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

- `infrastructure/config.py` and `container.py` do not exist yet. `PolicySettings` is built by hand in tests, and the approver list and group allowlist have no config source yet.
- The Rust engine is not started. See ADR-004 and ADR-006 in [DECISIONS.md](DECISIONS.md).
