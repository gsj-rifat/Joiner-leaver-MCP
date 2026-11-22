# Activity log

Milestones, work in progress and the next step. See [HOME.md](HOME.md) for the overview.

## Next step

Record the naive baseline: one prompt, no runbook search, no validation, scored on the dev split. This needs an LLM
provider. Gemini was chosen (ADR-008 in [DECISIONS.md](DECISIONS.md)). The step needs an `LLMClient` interface, a
Gemini adapter and an eval runner. The baseline numbers then set the CI thresholds.

The Rust policy engine can start at any time: the contract tests in `tests/contract/` and the pinned hash vector are ready.

## Milestones

| Date | Milestone |
|---|---|
| 2026-12-09 | Repository scaffold: package layout, tooling (uv, ruff, mypy, pytest), CI workflow, documentation set |
| 2026-12-10 | Policy core: entities, plan hash with golden vector, strict UPN check, `PolicyEngine` interface, Python engine, contract tests (89 tests) |
| 2026-12-10 | Synthetic data: role matrix and policy config, bilingual runbooks, 68 eval requests with derived gold plans, consistency tests (251 tests) |

## Planned order

1. Models and policy engine with unit tests. (Done)
2. Synthetic role matrix, runbooks and the eval set (60 to 80 requests, German and English, with adversarial cases). (Done)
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

- `infrastructure/config.py` and `container.py` do not exist yet. The YAML loaders and `build_policy_settings` exist, but nothing wires them into a running server, and the `DRY_RUN` environment variable is not read yet.
- The Rust engine is not started. See ADR-004 and ADR-006 in [DECISIONS.md](DECISIONS.md).
