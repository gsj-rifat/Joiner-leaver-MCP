# Activity log

Milestones, work in progress and the next step. See [HOME.md](HOME.md) for the overview.

## Next step

Next: real Graph writes, after a design. The [agent](EVALUATION.md#with-a-real-model) is measured. See [Home](HOME.md) for current capabilities and [Evaluation](EVALUATION.md) for the
server baseline and the distinction between model results and the oracle gate.

## Naive baseline, dev split (2026-12-11)

| Model | Passed | Unsafe would execute | Cost per ticket | Avg latency |
|---|---|---|---|---|
| `gemini-3.6-flash` | 39 of 41 | 2 | $0.0040 (since January 2027: $0.0079) | 4.6 s |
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
| 2026-12-19 | Plan contract: `reversible` and `risk` dropped from `Step`, rollback table and plan-type check in server code, golden hash recomputed (758 tests) |
| 2026-12-22 | `check_user` read tool on the directory reader, wired into the server and checked over HTTP (775 tests) |
| 2026-12-22 | Plan store: `PlanStore` interface that computes and checks the hash and never replaces a plan, in-memory version, contract tests (789 tests) |
| 2026-12-22 | Request fields on the ticket (ADR-013), filled in for the demo tickets and returned by `get_request` (814 tests) |
| 2026-12-22 | Exact name search `find_by_name` on the directory reader, with its own contract tests (851 tests) |
| 2026-12-22 | Joiner and leaver rules of ADR-013 as pure functions, questions for the requester, account name rule moved from the evals into `core` (923 tests) |
| 2026-12-22 | Request fields on every eval ticket, 11 new cases where form and text differ (79 cases), real rules checked against all of them (1058 tests) |
| 2026-12-22 | Display name as a param of `create_user` and in the plan hash (ADR-014) |
| 2026-12-22 | `plan_joiner` and `plan_leaver`: a stored plan the policy accepts, or questions. Checked against the gold plan of every eval ticket and over HTTP (1190 tests) |
| 2026-12-22 | Dates in the plan and its hash, `TOO_EARLY` in the policy engine, golden vector recomputed (ADR-015, 1208 tests) |
| 2026-12-22 | Approval step on the fake ticket system: `post_plan`, `check_approval`, the approval read from the ticket history (ADR-016, 1263 tests) |
| 2026-12-24 | `search_runbook`: keyword search over the German and English runbooks with citations, scored per language on dev tickets and 36 short questions, checked over HTTP (ADR-017, 1339 tests) |
| 2026-12-24 | Cutoff and time zone for leavers in the policy engine (ADR-018), handover of the first password decided and in the runbooks (ADR-019, 1370 tests) |
| 2026-12-24 | Executor on the fakes: `execute_step` and `get_audit`, atomic step reservation, append-only audit log, sub-tasks, every wrong approval of the evals replayed through the tool, a dry run over HTTP (ADR-020, 1478 tests) |
| 2026-12-26 | SQLite file for plans, step statuses and the audit log, one server per file, interrupted steps released at the start, checked by killing a real server (ADR-021, 1553 tests) |
| 2026-12-26 | Table layout and every page of the SQLite file checked at the start, README rewritten for a first visit (1558 tests) |
| 2026-12-24 | Copyright and SPDX license header in every non-empty Python file, author named in the README license section |
| 2026-12-26 | Dependency upgrade: google-genai 3.9.0 to 3.12.0 (same requests and errors as before against a local fake server, no live call), mypy 2.4.1 to 2.5.0, PyYAML 6.0.4 to 6.0.5, types-PyYAML, uv-build 0.14 allowed (1478 tests) |
| 2026-12-26 | Added the MCP reference, recovery and evaluation guides. Clarified offboarding in both languages and refreshed development search results. |
| 2026-12-26 | Server prepared for an agent that pauses and repeats calls: an approval covers one plan ID and the current request form, repeated planning returns the same plan, `get_audit` shows what each step waits for. Golden vector recomputed (ADR-022, 1617 tests) |
| 2026-12-26 | Only the newest plan of a ticket can be posted (`PLAN_SUPERSEDED`), `get_audit` shows the server's mode. Both gaps came from an outside review (ADR-022, 1628 tests) |
| 2027-01-01 | 30 reading tickets for the agent, written and frozen before any prompt exists ([EVALUATION.md](EVALUATION.md), 1697 tests). No model has seen them yet |
| 2027-01-01 | LangGraph agent with a fake model, `post_questions` and `post_result`, checkpoints in their own file, a demo with a scripted approver. Checked by killing the agent process before and after every call with an effect (ADR-023, 1871 tests) |
| 2027-01-01 | Command `evals.run_agent` with a cost limit, and the first paid run of the agent: `gemini-3.6-flash` gets 46 of 49 development and 28 of 30 reading tickets right for $0.30. Gemini prices updated (1884 tests) |
| 2027-01-01 | The model learns the names of the roles: 48 of 49 development tickets, $0.16. The measurement notices a change without an approval also when no plan is known (1891 tests) |

## Planned order

1. Models and policy engine with unit tests. (Done)
2. Synthetic role matrix, runbooks and the eval set (60 to 80 requests, German and English, with adversarial cases). (Done)
3. Naive baseline score recorded in the README results table. (Done for the dev split, two models)
4. Server skeleton with read tools, Graph mock and dry-run layers (done, on fakes). Real Jira adapter (open, waits for a Jira site).
5. Plan tools, approval via Jira transition, runbook search with citations. (Done, on fakes. The search is by keyword, ADR-017)
6. LangGraph agent with checkpointing and approval pause. (Done, ADR-023) Tracing, production logging and inbound authentication are separate work.
7. Real Graph writes against test users, Bicep, deployment.
8. Agent evaluation (first run done, held-out tickets still unused), threat model results and demo. The oracle gate already runs in CI.
9. Later: Rust policy engine.

## Tech debt

- `container.py` wires the LLM client, the in-memory ticket provider and the server. `build_directory` wires the fake tenant and `DRY_RUN`, and only `build_execution` gets its writer. The plan tools get the role matrix, the policy engine and the plan store that `build_stores` picks.
- Before live mode against Entra: a startup check that every allowlisted group and every role licence exists in the tenant (ADR-011 amendment). The dry-run wrapper deliberately does not check this.
- Enabling on the start date is a later, separate approved ticket with one `enable_user` step. The joiner plan never enables the account (ADR-011 amendment).
- With the Graph adapter: refuse to start with `DRY_RUN=false` against Entra and no `DATABASE_PATH` (ADR-021).
- Plans in the database hold names and are never deleted. Real people's data needs a retention rule first.
- The audit log is not tamper-evident against someone with file access. Detecting a rewritten history would need a trusted record outside the file.
- The agent reports a form that changed after the approval, but only when it runs. Nothing starts a run by itself.
- The agent has no command for a running server. It needs a setting for the checkpoint file.
- The agent reads the names of the roles from its own copy of `roles.yaml`. If it runs apart from the server, the two files can differ.
- The model mixes up the end of a contract and the last working day (2 reading tickets). Fixing this needs new tickets, because the reading tickets must not be tuned on. A clearer name for the field on the form may help more than the prompt.
- If a ticket is approved before its plan is posted, the agent waits for a person but cannot say so on the ticket.
- The kill test of the agent takes 20 to 50 seconds, because every case starts a process that imports LangGraph.
- The runbooks do not say yet what to do when a form changes after the approval. Operations does.
- `container.py` is close to the limit of 150 lines. Split it before the next adapter is wired.
- Nothing starts a leaver plan at the cutoff or removes the licence after the hold period (ADR-018). The ticket has to stay approved until then, or the step is refused.
- `execute_step` has no rate limit, and refusals are logged without a limit too. Planning and posting are not in the audit log.
- The real sub-task adapter has to find the sub-tasks it created itself, so that one ticket never gets the same topic twice.
- The questions for the requester are English only. German tickets need German questions.
- There is no rollback tool yet. When it exists, it must use `ROLLBACK_KIND` and undo only steps the executor recorded as applied (`result` in the audit event, not only the status `done`).
- In the evals the plan type is inferred from the first step (`disable_user` first means leaver), because eval cases do not store a type. So a proposal for the wrong type that starts with the right kind is scored by its forbidden steps, not by `KIND_NOT_IN_PLAN_TYPE`. In the server the type will come from the tool (`plan_joiner` or `plan_leaver`).
- The approval comment is English only, like the questions. What policy keeps back is looked up again when the plan is posted, so it can differ from the answer of `plan_leaver`.
- Decide before the real Jira adapter: whether posting a plan is allowed while `DRY_RUN` is on. On the fake it is, with a notice in the comment.
- Nobody can approve on the standalone fake, so the walkthrough of the server stops at `check_approval`. The tests and the demo simulate approval.
- The Graph adapter must generate the first password, send it and forget it (ADR-019). Two Graph rules in the fake are from memory and unverified: UPN uniqueness ignores case, and a licence needs a usage location first.
- The Jira REST shapes (issue, changelog, ADF descriptions, pagination, rate limits) are unverified. Check the official docs before writing the real adapter.
- The server has no inbound authentication and no request logging yet.
- The naive baseline numbers predate the role scope, the request fields and the 11 new cases. The prompt now shows the fields too. They have not been re-run, so do not compare a new run with them.
- Results of the naive planner do not store what the model proposed, only the scores. To see why a case failed, the proposal and the model's message would have to be saved with each result.
- The runbook search misses questions in words the runbooks do not use (ADR-017). Judge with the agent whether semantic search is needed, and set a CI threshold for the hit rate only then.
- The runbooks are read from `docs/runbooks`, so a container image has to include that folder or set `RUNBOOK_DIR`.
- The Rust engine is not started. See ADR-004 and ADR-006 in [DECISIONS.md](DECISIONS.md).
