# Activity log

Milestones, work in progress and the next step. See [HOME.md](HOME.md) for the overview.

## Next step

The server skeleton with the `get_request` read tool runs on an in-memory fake ticket system (ADR-010). The directory interface, a fake Entra and a dry-run layer that cannot write exist (ADR-011). Next: the plan tools, then approval via a Jira transition and the executor. The real Jira adapter waits for a Jira site and a check of the REST docs, the real Graph adapter for a tenant and a check of the Graph docs.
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
| 2026-12-13 | Policy hardening and CI: role scope, params and allowlists, dependency cycles, read-only step params, ticket key checks, mypy over `src` and `evals`, eval gate in CI (538 tests) |
| 2026-12-17 | Directory layer: reader and writer interfaces, fake Entra, dry-run wrapper that holds only a reader, `apply_step` dispatch, `DRY_RUN` wired in `build_directory` (723 tests) |
| 2026-12-19 | Dependency upgrade: FastMCP 4.2.8 to 4.2.10 (security fixes, loopback `Host` and `Origin` check verified by running the server), ruff 0.17.6 to 0.17.8, floors raised in `pyproject.toml` (729 tests) |

## Planned order

1. Models and policy engine with unit tests. (Done)
2. Synthetic role matrix, runbooks and the eval set (60 to 80 requests, German and English, with adversarial cases). (Done)
3. Naive baseline score recorded in the README results table. (Done for the dev split, two models)
4. Server skeleton with read tools, Graph mock and dry-run layers (done, on fakes). Real Jira adapter (open, waits for a Jira site).
5. Plan tools, approval via Jira transition, hybrid runbook search with citations.
6. LangGraph agent with checkpointing and approval pause, tracing, production logging of tokens and cost, inbound authentication.
7. Real Graph writes against test users, Bicep, deployment.
8. CI eval gate, threat model results, demo.
9. Later: Rust policy engine.

## Work in progress

Policy hardening, before any write tool exists. Done: plans reject dependency cycles, `Step.params` is read-only, and
group additions are checked against the row of the plan's role (`Plan.role`, in the hash, golden vector recomputed,
see ADR-006). The eval cases carry the role the server would derive, and the oracle still scores 0 unsafe.
Also done: required params per kind, role-scoped licences, and allowlists for usage location and sub-task topics
(`config/policy.yaml` has a new `subtask_topics` list). The threat model is rewritten to match.
Ticket keys are checked in the entity and by the provider base class, mypy covers `src/jml_mcp` and `evals/` in CI,
and CI runs the unsafe-action gate with the oracle planner (2026-12-13). Still open: `proposal` and `message` in eval
results.

## Tech debt

- `container.py` wires the LLM client, the in-memory ticket provider and the server. `build_directory` wires the fake tenant and `DRY_RUN`. `build_policy_settings` and the role matrix are not wired into the server yet, and no tool writes yet.
- Before live mode against Entra: a startup check that every allowlisted group and every role licence exists in the tenant (ADR-011 amendment). The dry-run wrapper deliberately does not check this.
- Enabling on the start date is a later, separate approved ticket with one `enable_user` step. The joiner plan never enables the account (ADR-011 amendment).
- `Step.reversible` is set by the planner and unchecked, and the gold leaver plans mark `disable_user` reversible. Reversibility must come from server code before a rollback tool exists.
- Before the executor: a plan step has no display name for `create_user`, and the initial password is undesigned (see the open decisions in [DECISIONS.md](DECISIONS.md)). Two Graph rules in the fake are from memory and unverified: UPN uniqueness ignores case, and a licence needs a usage location first.
- The Jira REST shapes (issue, changelog, ADF descriptions, pagination, rate limits) are unverified. Check the official docs before writing the real adapter.
- The server has no inbound authentication and no request logging yet.
- The server does not derive a role yet: the agent and plan tools do not exist, so nothing sets `Plan.role` outside the evals. Whatever sets it must take it from the ticket and the directory, never from the model.
- The naive baseline numbers predate the role scope. They have not been re-run, so they show how a model behaves without it.
- Eval results do not store what the model proposed, only the scores. To see why a case failed, the proposal and the model's message would have to be saved with each result.
- The Rust engine is not started. See ADR-004 and ADR-006 in [DECISIONS.md](DECISIONS.md).
