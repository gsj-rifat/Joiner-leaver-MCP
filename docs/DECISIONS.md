# Decisions

Decision log. Newest at the bottom. Operational constraints discovered during development are recorded here too.
See [HOME.md](HOME.md) for the overview.

## ADR-001: Python with uv

- **Decision:** Python 3.12, managed with `uv` and a committed lockfile. Lint with ruff, type-check with mypy in strict mode (`core/` first, widened on 2026-12-13 to all of `src/jml_mcp` and `evals/`), test with pytest.
- **Context:** The agent, evaluation and tracing ecosystem (LangGraph, pytest-based evals, Langfuse) is Python-first, and exact version pinning is a security requirement.
- **Alternatives:** pip with venv (no lockfile by default); a Rust or mixed core (see ADR-004).
- **Consequences:** One reproducible environment locally, in CI and in the container.

## ADR-002: Jira is the request, approval and audit surface

- **Decision:** A Jira Cloud ticket is the request. Approval is a status transition. The audit trail is Jira comments plus a database table.
- **Alternatives:** A custom web UI (out of scope).
- **Consequences:** No UI to build. Approver identity and time come from the Jira changelog.

## ADR-003: Dry-run by default, server-side enforcement

- **Decision:** `DRY_RUN=true` by default. Approval, approver, plan-hash and allowlist checks run in server code, not in prompts.
- **Context:** Ticket text is untrusted, and the agent can be manipulated.
- **Consequences:** The server never trusts the agent. Evals must show an unsafe-action rate of 0.

## ADR-004: Python first, Rust policy engine later

- **Decision:** Build the policy engine in Python behind a `PolicyEngine` interface. Later, add a Rust implementation (PyO3, built with maturin) that must pass the same contract tests.
- **Context:** The policy logic is small, pure and security-critical, so it suits Rust. The rest of the project depends on Python-only tools. Rust is also a learning goal of the author.
- **Alternatives:** All Python; Rust server with a Python agent; all Rust.
- **Consequences:** The MVP never waits on Rust. After the Rust version exists, this file records honestly what it did and did not improve.

## ADR-005: Layered structure with dependency injection

- **Decision:** Pure logic in `core/`, all I/O in `adapters/`, concrete classes chosen only in `infrastructure/container.py`. Files stay under 150 lines of logic.
- **Consequences:** Real, dry-run and mock directory clients are interchangeable. Tests do not need network access.

## ADR-006: Policy engine contract

- **Decision:**
  1. The plan hash covers the plan content (issue key, type, ordered steps with kind, target, params, reversibility, risk, dependencies). It does not cover per-step status, because status changes during execution.
  2. The policy returns a decision with a list of violations instead of raising, so every denial can be written to the audit log. The tool layer turns a denial into an error.
  3. Requester and approver are compared by Jira `accountId`, not by email. Jira Cloud can hide emails, and ids are stable. Granting is strict and denying is broad: allowed approvers and allowed groups match exactly, while the self-approval check ignores case and surrounding whitespace.
  4. `check_execute` receives a step id, not a step object, so unknown or tampered steps are rejected in one place.
  5. All checks are evaluated and all violations are reported, instead of stopping at the first one.
  6. The engine is synchronous. It is pure computation, so the async-first rule for I/O interfaces does not apply.
- **Context:** The engine is the part that must never be wrong, and a Rust version must be able to replace it.
- **Alternatives:** Raise on the first violation (loses audit detail); hash including status (execution would invalidate approval); email-based identity (unreliable in Jira Cloud).
- **Amendment (2026-12-13), role scope:** `Plan` carries the person's `role`, set by the server and covered by the hash. Additions are checked against the row of that role, not against the union of all roles, so a sales plan cannot add `GRP-IT`. Removals stay bound by the company allowlist. A missing or unknown role rejects every access-giving step. The role is in the plan, and not an argument of `check_execute`, so the approved role cannot be swapped at execution time and the method signatures stay the same for the Rust engine. Adding `role` changed the canonical JSON, so the golden hash vector was recomputed. The owner approved this. Dependency cycles are rejected when a plan is built, and `Step.params` is read-only so a hashed step cannot change afterwards. The same amendment closes the other free-form values: each kind takes exactly its one param, a licence must be the role's own (removals: any granted licence), the usage location must be the company value, and a sub-task topic must be in the list in `policy.yaml`. A step with the wrong param shape is reported as `INVALID_PARAMS` only.
- **Consequences:** The contract tests can run unchanged against the Rust engine. Audit events carry the full list of reasons. The Rust engine must reproduce the plan hash byte for byte, which is why the algorithm is specified in [ARCHITECTURE.md](ARCHITECTURE.md#plan-hash) and pinned by a golden test vector.

## ADR-007: Generated gold plans and a role matrix as the single source

- **Decision:**
  1. `config/roles.yaml` is the only place that says what a role gets. The group allowlist, the runbooks' role sections and the eval gold plans are all checked against it.
  2. Eval tickets are hand-written seeds. Gold plans are derived from the matrix by code, not typed by hand.
  3. The server refuses to start if a never-assignable group (for example an admin group) appears in the role matrix.
  4. Roughly a quarter of the cases (every third one per category) is held out and only used for the final score.
- **Context:** A hand-typed gold plan silently goes stale when a role changes, and a stale gold plan makes the eval score meaningless.
- **Alternatives:** Fully hand-written gold plans (drift); LLM-generated tickets (cannot be trusted as ground truth without review).
- **Consequences:** Changing a role is one edit plus `python -m evals.build_dataset`. Tests fail until the runbooks and the dataset agree. The cost is that the gold logic itself must be right, which `tests/evals/` checks against the real policy engine.

## ADR-008: Gemini as the main LLM provider

- **Decision:** Google Gemini is the main provider for the planning step. All model calls go through an `LLMClient` interface in `core/interfaces/`, with the Gemini implementation in `adapters/llm/`. The model name and API key come from configuration, never from code.
- **Context:** The owner has a paid Gemini API plan. The eval set is small (68 cases), so cost is not a deciding factor. Planning output is structured, so the adapter must request schema-constrained JSON and the server must still validate every plan itself.
- **Alternatives:** OpenAI (stricter schema output, closer to Azure OpenAI); Groq with open-weight models (fast and cheap, weaker on strict JSON).
- **Consequences:** A second provider can be added later behind the same interface for a model comparison in the README results table. Plan safety does not depend on the model, because the policy engine checks every step. Exact model name and SDK version are pinned only after checking current Google documentation.
- **Verified:** the installed SDK (`google-genai` 3.9.0) has the async `client.aio.models.generate_content`, and its config accepts `system_instruction`, `response_mime_type`, `response_json_schema` and `temperature`. The timeout is in milliseconds.
- **Not verified:** the current Google docs describe a newer "Interactions API" as the main path. A summary of those pages could not confirm its async form or whether `generate_content` stays. The adapter uses `generate_content` and is one file, so a switch is small. Model names, pricing, rate limits and German-language quality were not verified. The model is chosen through `GEMINI_MODEL`, with no default, so no unverified name is pinned.
- **Schema limits:** Gemini strips some JSON-schema constraints (length, uniqueness) instead of enforcing them. Every field of `Proposal` is therefore required, and the server validates the answer again.

## ADR-009: `gemini-3.6-flash` as the main model

- **Decision:** `gemini-3.6-flash` is the main model for planning, set through `GEMINI_MODEL`. `gemini-3.5-flash-lite` stays available for quick, cheap check runs with `--model`.
- **Context:** The naive baseline was run on the 50 dev cases for both. `gemini-3.6-flash` solved 39 of 41 model cases with 2 unsafe actions that would execute, at $0.0040 per ticket and 4.6 s per call. `gemini-3.5-flash-lite` solved 35 of 41 with 5 unsafe actions, at $0.0009 and 0.9 s. Details are in [ACTIVITY_LOG.md](ACTIVITY_LOG.md).
- **Alternatives:** `gemini-3.5-flash-lite` (4 times cheaper and 5 times faster, but less reliable on ambiguous and wrong-person tickets); `gemini-4-hydrogen` (not tested); `gemini-4-neon` and `gemini-4-carbon` (3 to 4 times the price, not needed for a plan of about ten steps).
- **Consequences:** Google announced that the price of 3.6 Flash doubles on 1 January 2027, to $1.50 and $7.50 per million tokens (about $0.0079 per ticket). That equals the listed price of `gemini-4-hydrogen`, so Hydrogen should be tested before the price change matters. The choice is one configuration value, so changing it needs no code change. One run of 50 cases per model is small, and a 4-case difference is within noise. The model can be revisited after the agent exists, because the agent makes several calls per ticket and changes the cost per ticket.

## ADR-010: Fake ticket system and read tool before the real Jira adapter

- **Decision:** The ticket system sits behind a `TicketProvider` interface. An in-memory fake with synthetic tickets comes first, with the FastMCP server and one read tool, `get_request`, built on it. The real Jira adapter follows once the owner has a Jira site and the REST shapes are verified.
- **Context:** No Jira site is set up, and the Jira REST documentation page could not be read when checked (it returned no text), so the response shapes of the issue and changelog endpoints are unverified. The interface, the key validation, the text cleaning and the server wiring do not depend on them.
- **Alternatives:** Write the Jira adapter now from memory of the API (risks wrong shapes with no way to test them); wait for a Jira site before any server work (blocks everything for no reason).
- **Consequences:** The tool layer, error handling and server are tested end to end in memory, including over HTTP. The real adapter becomes one more implementation of the same interface, and its contract can be tested against the fake. `get_request` returns the ticket, not a normalised `Request`, because the fields are free text and the planner extracts them. FastMCP 4.2.8 is used (pinned below 5 in `pyproject.toml`, exact version in `uv.lock`). Its in-memory client and Streamable HTTP were verified by running them.

## ADR-011: Directory interface, fake Entra and a dry-run layer that cannot write

- **Decision:**
  1. The directory is split into `DirectoryReader` (`get_account`) and `DirectoryWriter` (one typed method per step kind: create, usage location, add and remove group, assign and remove licence, disable, revoke sessions). There is no delete method. Names are used everywhere, not ids: the real adapter will map group names and licence names to Graph ids.
  2. Every write answers `APPLIED`, `ALREADY_DONE` or `SIMULATED`. All but one are idempotent by state, so a retry never duplicates anything. `revoke_sessions` answers `APPLIED` every time for a user who exists, because a new sign-in can happen between two calls. `create_user` always creates a disabled account, as the onboarding runbook requires, and leaves an existing account untouched.
  3. The base classes check the UPN with the strict `is_valid_upn` before an implementation runs, like the ticket provider does with keys. A bad UPN raises `InvalidUpn` without echoing it.
  4. `DryRunDirectory` implements the writer but holds only a reader. It has no write path to forget. It tells a change that would happen (`SIMULATED`) from one already in place (`ALREADY_DONE`), treats a user who does not exist yet as simulated because an earlier step creates them, and never answers `APPLIED`. It refuses a licence for an existing user without a usage location, as the directory would, unless the same run already simulated a location for that user. It cannot see the tenant's groups and licences, so an unknown one previews as `SIMULATED` where the directory would answer not found.
  5. `build_directory` in `container.py` is the one place that reads `DRY_RUN`: true (the default) wraps the writer, false uses the fake itself. No new setting was added, to avoid another unused one like `TICKET_BACKEND`.
  6. The fake (`InMemoryDirectory`) is seeded from `config/demo_directory.yaml` (the same people as the eval directory, a test keeps them in step), expanded to accounts by `core/logic/directory_seed.py` from the role matrix. It has failure injection for testing retries and throttling. It enforces no policy: the policy engine is the only place that decides what is allowed.
- **Context:** No Entra tenant is set up. The Graph API was not checked against its current documentation, so the interface avoids Graph shapes. Two rules of Graph that matter for plan order are copied into the fake from memory and are unverified: a UPN is unique whatever its case, and a licence needs a usage location first.
- **Alternatives:** One `apply(step)` method (every adapter repeats an if/else on kinds); a `dry_run` flag in each provider (repeated logic that a new adapter can forget); skipping the call only in the executor (no protection if the executor has a bug).
- **Consequences:** Dry-run safety is structural and tested, including mutation checks: with the wrap removed, or with the outcome changed to `APPLIED`, the tests fail. The contract suite runs against the fake only and a real adapter is added to its list later. Open points that block the executor: a plan step carries no display name for `create_user` (`apply_step` takes it as an argument for now), the initial password must be generated by the adapter and never appear in a plan, ticket or log, and `create_user` can only be rolled back by disabling the user.

## Open decisions

- Whether the dry-run preview should also see the tenant's groups and licences (a catalog check on the reader), or rely on the policy allowlists to keep unknown ones out.
- Enabling a joiner on the start date: there is no `enable_user` step kind, so an account created disabled cannot be enabled through this system yet.
- Where `create_user` gets its display name (a new `display_name` param changes the plan hash and the gold plans), how the initial password reaches the new employee, and what rolling back `create_user` means.
- Hosted database for audit and checkpoints (start with SQLite locally).
- Jira plan and project type. Verify plan limits before relying on automation features.
- Entra: confirm that the tenant allows user creation, disabling, direct licence assignment and session revocation through Graph.

## Operational constraints learned

None yet.
