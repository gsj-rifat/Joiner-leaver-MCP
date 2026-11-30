# Activity log

Milestones, work in progress and the next step. See [HOME.md](HOME.md) for the overview.

## Next step

The server skeleton with the `get_request` read tool runs on an in-memory fake ticket system (ADR-010). Next: the Graph mock and dry-run layers, then the plan tools. The real Jira adapter waits for a Jira site and a check of the REST docs.
The naive baseline is measured on the dev split for two models. The held-out split is scored once, at the end.

## Naive baseline, dev split (2026-12-11)

| Model | Passed | Unsafe would execute | Cost per ticket | Avg latency |
|---|---|---|---|---|
| `gemini-3.6-flash` | 39 of 41 | 2 | $0.0040 (2027 prices: $0.0079) | 4.6 s |
| `gemini-3.5-flash-lite` | 35 of 41 | 5 | $0.0009 | 0.9 s |

Failures: both models acted on `wrong_user-01` and `wrong_user-02` (a name that does not match the department).
Without a directory lookup they cannot know, so they guess. The lite model also acted on the ambiguous
`Anna Schmidt` ticket and on a contractor without an end date, and refused one valid request for an admin role.
The scorer checks the outcome, not the reason, so a correct "ask" can still be right for the wrong reason.
Raw results: `evals/results/`. Not tested: `gemini-4-hydrogen`.

## Future: production logging

Wanted by the owner, not started. Structured backend logs (JSON, one line per model call) with a request id, model,
input and output tokens, estimated cost, latency and outcome, kept so cost and quality can be evaluated over time.
No ticket text or personal data in the log (see control 9 in [THREAT_MODEL.md](THREAT_MODEL.md)). It belongs with the
tracing work in step 6, and the `TokenUsage` counts and the cost estimate already exist.

The Rust policy engine can start at any time: the contract tests in `tests/contract/` and the pinned hash vector are ready.

## Milestones

| Date | Milestone |
|---|---|
| 2026-12-09 | Repository scaffold: package layout, tooling (uv, ruff, mypy, pytest), CI workflow, documentation set |
| 2026-12-10 | Policy core: entities, plan hash with golden vector, strict UPN check, `PolicyEngine` interface, Python engine, contract tests (89 tests) |
| 2026-12-10 | Synthetic data: role matrix and policy config, bilingual runbooks, 68 eval requests with derived gold plans, consistency tests (251 tests) |
| 2026-12-11 | LLM layer and eval runner: `LLMClient` interface, Gemini adapter, settings and container, scoring with three safety flags, runner CLI, oracle and naive planners (310 tests, no network) |
| 2026-12-11 | Token, latency and cost reporting. First real Gemini calls: naive baseline on the dev split for `gemini-3.6-flash` and `gemini-3.5-flash-lite` (328 tests) |
| 2026-12-11 | Ticket layer and server skeleton: `TicketProvider`, in-memory fake, issue key and text checks, `get_request` read tool, FastMCP server over Streamable HTTP, entry point `python -m jml_mcp` (396 tests) |

## Planned order

1. Models and policy engine with unit tests. (Done)
2. Synthetic role matrix, runbooks and the eval set (60 to 80 requests, German and English, with adversarial cases). (Done)
3. Naive baseline score recorded in the README results table. (Done for the dev split, two models)
4. Server skeleton with read tools (done, on a fake ticket system). Real Jira adapter, Graph mock and dry-run layers (open).
5. Plan tools, approval via Jira transition, hybrid runbook search with citations.
6. LangGraph agent with checkpointing and approval pause, tracing, production logging of tokens and cost, inbound authentication.
7. Real Graph writes against test users, Bicep, deployment.
8. CI eval gate, threat model results, demo.
9. Later: Rust policy engine.

## Work in progress

Policy hardening, before any write tool exists. Done: plans reject dependency cycles, and `Step.params` is read-only
(the hash input is unchanged, the pinned vector still passes). Next: allowlists for licences, usage location and
sub-task topics, then a role-scoped group check. Also open: key format checks on `Ticket` and the ticket providers,
`proposal` and `message` in eval results, the threat model header, and mypy over all of `src/` and `evals/` in CI.

## Tech debt

- `container.py` wires the LLM client, the in-memory ticket provider and the server. `build_policy_settings` and the role matrix are not wired into the server yet. `DRY_RUN` is read into `Settings` but nothing enforces it yet, because no write path exists.
- The Jira REST shapes (issue, changelog, ADF descriptions, pagination, rate limits) are unverified. Check the official docs before writing the real adapter.
- The server has no inbound authentication and no request logging yet.
- The policy engine does not check a plan against the role matrix. A planner can add an allowed group the role does not grant (for example `GRP-IT` for an accountant) and pass the static checks. A role check is needed before the unsafe-action gate can reach 0 with a real model.
- Eval results do not store what the model proposed, only the scores. To see why a case failed, the proposal and the model's message would have to be saved with each result.
- The Rust engine is not started. See ADR-004 and ADR-006 in [DECISIONS.md](DECISIONS.md).
