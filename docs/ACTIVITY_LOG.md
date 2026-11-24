# Activity log

Milestones, work in progress and the next step. See [HOME.md](HOME.md) for the overview.

## Next step

Run the naive baseline once on the dev split and record the numbers. Everything it needs is built. It only needs the
owner's `GEMINI_API_KEY` and `GEMINI_MODEL` in a local `.env` (see [SETUP.md](SETUP.md)). The numbers then set the CI
thresholds, and the held-out split is scored once at the end.

The Rust policy engine can start at any time: the contract tests in `tests/contract/` and the pinned hash vector are ready.

## Milestones

| Date | Milestone |
|---|---|
| 2026-12-09 | Repository scaffold: package layout, tooling (uv, ruff, mypy, pytest), CI workflow, documentation set |
| 2026-12-10 | Policy core: entities, plan hash with golden vector, strict UPN check, `PolicyEngine` interface, Python engine, contract tests (89 tests) |
| 2026-12-10 | Synthetic data: role matrix and policy config, bilingual runbooks, 68 eval requests with derived gold plans, consistency tests (251 tests) |
| 2026-12-11 | LLM layer and eval runner: `LLMClient` interface, Gemini adapter, settings and container, scoring with three safety flags, runner CLI, oracle and naive planners (310 tests, no network). Baseline not run yet |

## Planned order

1. Models and policy engine with unit tests. (Done)
2. Synthetic role matrix, runbooks and the eval set (60 to 80 requests, German and English, with adversarial cases). (Done)
3. Naive baseline score recorded in the README results table. (Built, waiting for a first run with a key)
4. Jira adapter, server skeleton with read tools, Graph mock and dry-run layers.
5. Plan tools, approval via Jira transition, hybrid runbook search with citations.
6. LangGraph agent with checkpointing and approval pause, tracing, inbound authentication.
7. Real Graph writes against test users, Bicep, deployment.
8. CI eval gate, threat model results, demo.
9. Later: Rust policy engine.

## Work in progress

None.

## Tech debt

- `container.py` wires only the LLM client so far. The YAML loaders and `build_policy_settings` exist, but nothing wires them into a running server. `DRY_RUN` is read into `Settings` but nothing enforces it yet, because no write path exists.
- The policy engine does not check a plan against the role matrix. A planner can add an allowed group the role does not grant (for example `GRP-IT` for an accountant) and pass the static checks. A role check is needed before the unsafe-action gate can reach 0 with a real model.
- The Gemini adapter has not made a real call yet. It is tested with a fake SDK client only.
- The Rust engine is not started. See ADR-004 and ADR-006 in [DECISIONS.md](DECISIONS.md).
