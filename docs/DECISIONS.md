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
  1. The plan hash covers the plan content (issue key, type, ordered steps with kind, target, params, dependencies; reversibility and risk were dropped from steps by the second amendment). It does not cover per-step status, because status changes during execution.
  2. The policy returns a decision with a list of violations instead of raising, so every denial can be written to the audit log. The tool layer turns a denial into an error.
  3. Requester and approver are compared by Jira `accountId`, not by email. Jira Cloud can hide emails, and ids are stable. Granting is strict and denying is broad: allowed approvers and allowed groups match exactly, while the self-approval check ignores case and surrounding whitespace.
  4. `check_execute` receives a step id, not a step object, so unknown or tampered steps are rejected in one place.
  5. All checks are evaluated and all violations are reported, instead of stopping at the first one.
  6. The engine is synchronous. It is pure computation, so the async-first rule for I/O interfaces does not apply.
- **Context:** The engine is the part that must never be wrong, and a Rust version must be able to replace it.
- **Alternatives:** Raise on the first violation (loses audit detail); hash including status (execution would invalidate approval); email-based identity (unreliable in Jira Cloud).
- **Amendment (2026-12-13), role scope:** `Plan` carries the person's `role`, set by the server and covered by the hash. Additions are checked against the row of that role, not against the union of all roles, so a sales plan cannot add `GRP-IT`. Removals stay bound by the company allowlist. A missing or unknown role rejects every access-giving step. The role is in the plan, and not an argument of `check_execute`, so the approved role cannot be swapped at execution time and the method signatures stay the same for the Rust engine. Adding `role` changed the canonical JSON, so the golden hash vector was recomputed. The owner approved this. Dependency cycles are rejected when a plan is built, and `Step.params` is read-only so a hashed step cannot change afterwards. The same amendment closes the other free-form values: each kind takes exactly its one param, a licence must be the role's own (removals: any granted licence), the usage location must be the company value, and a sub-task topic must be in the list in `policy.yaml`. A step with the wrong param shape is reported as `INVALID_PARAMS` only.
- **Second amendment (2026-12-19), reversibility and plan type:** `Step` no longer has `reversible` or `risk`. Both came from the planner and nothing checked them, and the gold leaver plans marked `disable_user` reversible. Reversibility now follows from the step kind in server code: `ROLLBACK_KIND` in `core/logic/step_kinds.py` maps `create_user` to `disable_user`, `add_group` to `remove_group` and `assign_license` to `remove_license`. A rollback may only take access away, so every kind that removes access (`disable_user`, `revoke_sessions`, `remove_group`, `remove_license`) is irreversible, and so are `set_usage_location` and `create_subtask`, which give no access. Rolling back an offboarding can never turn the account back on. Risk is not modelled until something needs it. The same amendment adds a plan-type check: `KINDS_BY_TYPE` lists the kinds each type may hold (a joiner plan creates and grants, a leaver plan disables and removes, a sub-task fits both), and a step outside its plan's type gets `KIND_NOT_IN_PLAN_TYPE` in `validate_plan` and `check_execute`. Dropping the two fields changed the canonical JSON, so the golden hash vector was recomputed. The owner approved this. When `enable_user` is added for the start-day ticket (ADR-011 amendment), it gets a plan type of its own, so no joiner or leaver plan can hold it.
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
- **Consequences:** The tool layer, error handling and server are tested end to end in memory, including over HTTP. The real adapter becomes one more implementation of the same interface, and its contract can be tested against the fake. `get_request` returns the ticket, not a normalised `Request`, because the fields were free text and the planner was to extract them (changed by ADR-013: the ticket carries request fields). FastMCP 4.2.10 is used (at least 4.2.10 and below 5 in `pyproject.toml`, exact version in `uv.lock`; raised from 4.2.8 on 2026-12-19 for security fixes). Its in-memory client and Streamable HTTP were verified by running them. Since 4.2.9, `run()` on a loopback host rejects a foreign `Host` header (421) or `Origin` header (403); checked by running the server. A tunnel or reverse proxy would need its hostname in `FASTMCP_HTTP_ALLOWED_HOSTS`.

## ADR-011: Directory interface, fake Entra and a dry-run layer that cannot write

- **Decision:**
  1. The directory is split into `DirectoryReader` (`get_account`) and `DirectoryWriter` (one typed method per step kind: create, usage location, add and remove group, assign and remove licence, disable, revoke sessions). There is no delete method. Names are used everywhere, not ids: the real adapter will map group names and licence names to Graph ids.
  2. Every write answers `APPLIED`, `ALREADY_DONE` or `SIMULATED`. All but one are idempotent by state, so a retry never duplicates anything. `revoke_sessions` answers `APPLIED` every time for a user who exists, because a new sign-in can happen between two calls. `create_user` always creates a disabled account, as the onboarding runbook requires, and leaves an existing account untouched.
  3. The base classes check the UPN with the strict `is_valid_upn` before an implementation runs, like the ticket provider does with keys. A bad UPN raises `InvalidUpn` without echoing it.
  4. `DryRunDirectory` implements the writer but holds only a reader. It has no write path to forget. It tells a change that would happen (`SIMULATED`) from one already in place (`ALREADY_DONE`), treats a user who does not exist yet as simulated because an earlier step creates them, and never answers `APPLIED`. It refuses a licence for an existing user without a usage location, as the directory would, unless the same run already simulated a location for that user. It does not check whether a group or licence exists (see the amendment below).
  5. `build_directory` in `container.py` is the one place that reads `DRY_RUN`. The tools get a `Directory(reader, writer_for_plan)` and ask for a new writer at the start of each plan. True (the default) gives a new wrapper around the same reader each time, so what one preview simulated never counts for the next ticket. False gives the fake itself. No new setting was added, to avoid another unused one like `TICKET_BACKEND`.
  6. The fake (`InMemoryDirectory`) is seeded from `config/demo_directory.yaml` (the same people as the eval directory, a test keeps them in step), expanded to accounts by `core/logic/directory_seed.py` from the role matrix. It has failure injection for testing retries and throttling. It enforces no policy: the policy engine is the only place that decides what is allowed.
- **Context:** No Entra tenant is set up. The Graph API was not checked against its current documentation, so the interface avoids Graph shapes. Two rules of Graph that matter for plan order are copied into the fake from memory and are unverified: a UPN is unique whatever its case, and a licence needs a usage location first.
- **Alternatives:** One `apply(step)` method (every adapter repeats an if/else on kinds); a `dry_run` flag in each provider (repeated logic that a new adapter can forget); skipping the call only in the executor (no protection if the executor has a bug).
- **Consequences:** Dry-run safety is structural and tested, including mutation checks: with the wrap removed, or with the outcome changed to `APPLIED`, the tests fail. The contract suite runs against the fake only and a real adapter is added to its list later. Open points that block the executor: a plan step carries no display name for `create_user` (settled in ADR-014), and the initial password must be generated by the adapter and never appear in a plan, ticket or log.
- **First use (2026-12-22), `check_user`:** the read tool gets the `DirectoryReader` only, never the `Directory` bundle, so the server has no writer to call by mistake. A missing user is an answer (`exists: false`) and a failed lookup is an error, because the two lead a planner to opposite plans. Alternative: raise for a missing user as `get_request` does for a ticket (rejected, since a joiner is expected to be missing).
- **Amendment (2026-12-17), two open points closed:**
  1. **No catalog in the dry-run wrapper.** A name reaches the writer only after the policy engine accepted the plan: additions are bound to the role row, removals and licences to the company allowlists. On the fake, `build_directory` builds the tenant catalog from the same files (the group allowlist, the never-assignable groups and each role's licence), so a dry-run preview cannot disagree with a live fake call about a missing group or licence. They can disagree only when the allowlists drift from a real tenant. That is closed by a startup check before `DRY_RUN=false` against Entra: every allowlisted group and every role licence must exist in the tenant, or live mode refuses to start. A reader method that lists the catalog waits until that check is not enough. Passing the allowlists into the wrapper would blur two failures that must stay apart: policy rejects a forbidden group that exists (such as `GRP-IT-Admins`), the directory reports a missing one.
  2. **The joiner plan never enables the account.** The runbook asks for the account at least five working days ahead and keeps it disabled until the morning of the start date. The joiner plan runs when the ticket is approved, so an `enable_user` step there would enable the person days early. The joiner plan stops at a disabled account, usage location, groups, licence and the hardware sub-task, as the scope and the gold plans do. Rolling back `create_user` is `disable_user`, which answers `ALREADY_DONE` on a new account. When the start morning is automated, it becomes a second approved ticket whose only directory step is `enable_user`: no params, a repeat answers `ALREADY_DONE`, its rollback is `disable_user`. A leaver's `disable_user` stays irreversible, so rolling back an offboarding can never turn the account back on.

## ADR-012: Plan store that never replaces a plan

- **Decision:** Plans are kept behind a `PlanStore` interface with `save` and `get`. The base class computes the hash on save and checks id and hash on load. A plan id can be saved once. A new plan may only hold pending steps. An in-memory version comes first.
- **Context:** An approval is bound to a plan hash, so the executor needs the exact plan that was shown to the approver. The step status is outside the hash (ADR-006), so nothing downstream would notice a new plan that claims a step already ran.
- **Alternatives:** Let a save replace a plan (an approved plan could be swapped, and only the hash check would be left to notice); accept a second save with identical content (it would hide a bug that reuses ids, and could silently drop a status change, which the hash does not show); start with SQLite (the database is still an open decision, and the contract tests let it be added without changing callers).
- **Consequences:** A changed plan is a new plan with a new id and needs a new approval. The step status during execution needs its own method, added with the executor. The hash in the store is no proof on its own: whoever can write to the store could change a plan and its hash together, so the executor must compare with the hash read from Jira.

## ADR-013: The person and the role come from ticket fields, never from the model

- **Decision:**
  1. A ticket carries request fields that the requester fills in: request type, person's name, role (a key of the role matrix), start or end date, and an optional UPN for a leaver. `Ticket.fields` holds them. A blank field is `None` and is never guessed from the text.
  2. The plan tools take the ticket key only. The server reads the fields itself, so the agent can pass in neither a person nor a role, and the server builds the steps.
  3. Joiner: the role must be in the matrix. The server builds the UPN from the name with the runbook rule. If that UPN exists, it stops and asks, because `create_user` would answer `ALREADY_DONE` and the groups would go to the existing person.
  4. Leaver: the name must match exactly one account, otherwise the server asks for the UPN. A role that is given must fit the groups of the account. Removals come from what the account really holds, and a group that policy does not let the plan remove is shown to the approver.
- **Status:** point 1 is built, on the fake ticket system. The name search that point 4 needs is built (`find_by_name`): it matches the full name exactly apart from case, spaces and German spellings, never suggests a similar name, and is not offered as an MCP tool, because the server has no authentication and it would let any local process look people up by name. The rules in points 3 and 4 and the plan tools of point 2 are built (2026-12-22). Details settled while building: a stated leaver role fits when the account holds all groups of that role, a leaver needs a last day, the role never decides between namesakes (the runbook asks), and a name with a letter that has no plain spelling is a question instead of a changed name. How Graph can search by name is unverified.
- **Context:** No eval ticket that leads to a plan contains a UPN, and the directory holds no role. On the 50 dev cases, matching directory names in the text and comparing the department gave the expected answer for all 17 leaver-type cases. Reading the role from the text gave a wrong role in 1 of 29 joiner-type cases ("Marketing, same access as Mr Neumann from Sales" became sales) and two roles in 2 more. The cases are synthetic and few.
- **Alternatives:** Let the model pick the person and role from the text and have the server check them (the role would still depend on the model, and "like Mr Neumann from Sales" would pass); let the server scan the text (a misspelled leaver and a manager's signature would match the manager alone).
- **Consequences:** Text hidden in a description can no longer change who or which role a plan is for. The requester still can, by filling in a wrong value, so the human approval stays the last barrier. The model does less: it spots contradictions and requests that are out of scope, asks questions and cites runbooks. A ticket without fields goes back to the requester. The eval tickets have the fields since 2026-12-22, and the rules ask exactly the expected questions on all of them. In the four `field_conflict` cases the form is valid and only the text contradicts it, so the rules alone would plan. Unverified until a Jira site exists: which field types the Jira plan offers and how the REST API returns them. An adapter must turn a value it cannot read into a missing field, not into a failed ticket.

## ADR-014: The display name of a new account is part of the plan

- **Decision:** `create_user` takes exactly one param, `display_name`. The server takes it from the name field of the ticket. The policy engine accepts one line of up to 200 printable characters and rejects anything else as `INVALID_PARAMS`.
- **Context:** The directory needs a display name, and a plan step carried none. The hash covers the params, so the approver sees the exact name and nobody can change it afterwards.
- **Alternatives:** Read it from the ticket when the plan runs (the ticket can be edited after the approval); derive it from the account name (umlauts and capitals are lost).
- **Consequences:** Every joiner plan has another hash than before. No real plan existed. The way the hash is computed did not change, so the golden vector stays. The eval gold plans carry the name as the key of `create_user`, and a planner has to give it exactly. A name that contains invisible or direction changing characters is rejected, because the approver would read something else than what gets stored.

## ADR-015: The dates are part of the plan, and the engine refuses a step that is too early

- **Decision:** `Plan` carries `start_date` and `end_date` from the ticket form, covered by the hash. A joiner plan cannot exist without a start date, a leaver plan not without the last working day. `check_execute` takes `today` and answers `TOO_EARLY` for a leaver step before its first day: the last working day for the account, sessions and groups, and the hold period later for the licence.
- **Context:** An approval can come weeks before the last day. Without a date an approved plan could have run at once, locked the person out and removed the licence without the hold period.
- **Alternatives:** Let the executor or the agent wait (the rule would sit outside the engine and its contract tests); store a date in every step (repeats what follows from the kind, and a wrong one would need its own check); read the date from the ticket when the plan runs (it can be edited after the approval).
- **Consequences:** The canonical JSON has two more keys, so the golden hash vector was recomputed. `check_execute` has a new required argument, also for the Rust engine. The hold period comes from the settings and is not in the hash, so changing it moves the licence step of plans that are already approved. A new last day needs a new plan and a new approval. The eval gold plans are all checked on one fixed day, because the evals measure who and what, not when.

## ADR-016: The approval is read from the ticket, and covers the plan that was shown on it

- **Decision:** The server posts the plan on the ticket itself, with its hash. An approval is the latest move of the ticket to the approved status, and it covers the newest plan that was on the ticket before that move. A plan posted later voids it. The agent passes in a plan id and nothing else, and no interface can change a status.
- **Context:** The policy engine already compares the approved hash with the plan, but nothing said where that hash comes from. The approver can only approve what they saw.
- **Alternatives:** Let the agent post the plan (it could show one plan and store another); let the approver type the hash (nobody checks 64 characters by eye); keep the older approval when a newer plan is posted (two plans could then run for one request).
- **Consequences:** After an approval a changed plan needs the ticket to be moved back, posted on and approved again. Posting a plan writes to the ticket even in dry run, and the comment then says so. For the real adapter: only comments by the server's own account that were never edited may count, and the whole history has to be read, every page of it. How Jira shows edits, paginates the history and orders a comment and a move within the same second is unverified.

## ADR-017: Runbook search starts with keywords, semantic search only if the numbers need it

- **Decision:**
  1. `search_runbook(query, k)` ranks the runbook sections with BM25 over words. The brief and the first architecture said "hybrid" (keywords plus embeddings). Keyword search is the first stage of that. Semantic search is added only if measured results need it, behind the same `Retriever` interface.
  2. A section is what stands between two anchors, returned whole. The server refuses to start if a section is not exactly once in each language, because a citation such as `onboarding#checklist` stands for both. Both languages are searched, and each section is returned once, in the better matching one.
  3. Words are compared without case, with umlauts written out, without common endings, and a compound also counts as a runbook word it starts or ends with (`Laptoprückgabe` finds `Rückgabe`). No dictionary and no new package. Headings count three times.
  4. No matching word gives an empty answer, not an error. There is no score cutoff.
  5. Runbook text explains and never decides. Only the read tool gets the `Retriever`. A test lists the files that may import it, and no plan, approval or policy code is among them.
- **Context:** Ten short files with 18 sections per language. Measured on the dev split, 28 German and 30 English tickets, with the ticket text as the query, and on 36 short questions written by hand before the search was scored on them:

  | Query | Language | Top 1 | Top 3 | Top 5 |
  |---|---|---|---|---|
  | Ticket text | German | 11 of 28 | 25 of 28 | 26 of 28 |
  | Ticket text | English | 17 of 30 | 23 of 30 | 26 of 30 |
  | Fixed answer for tickets | German | 13 of 28 | 22 of 28 | 22 of 28 |
  | Fixed answer for tickets | English | 10 of 30 | 23 of 30 | 23 of 30 |
  | Short question | German | 14 of 18 | 15 of 18 | 17 of 18 |
  | Short question | English | 9 of 18 | 13 of 18 | 13 of 18 |

  The fixed answer always returns the sections that are expected most often and never looks at the query. On tickets it is nearly as good, because most tickets expect the same three sections. So the hit rate on tickets says little on its own. The report therefore also shows the average per section (top 3: 65% German and 62% English, the fixed answer 23% each), and the short questions, where a fixed answer reaches 3 of 18.
- **Alternatives:** Pieces of four letters instead of words (a tie on tickets, 48 of 58 in the top 3, but "What is the capital of France" matched 13 sections); a cutoff on the score ("Lizenz" scored lower than "xylophone banana", so good answers would go first); a list of synonyms (it would be written to fit the dev cases); embeddings now (a paid call or a large package, before a need was measured).
- **Consequences:** A question in words the runbooks do not use is missed: "sign off" for approve, "Handy" for Diensthandy, "consultants" for contractors. 8 of the 36 questions miss the top 3 for this kind of reason, and out-of-scope tickets rarely find their section. A stray shared word still returns passages, so a passage is no proof that the runbooks cover a question. Whether this needs semantic search is judged with the agent, which writes its own queries and can try again. The questions were written by someone who knew the runbooks, so they are probably easier than real ones. They were not used for tuning and must not be: for tuning, write new ones. The held-out split was not scored.
- **Re-measured (2026-12-24), after ADR-018 and ADR-019 added text to the runbooks:** nothing was tuned. Top 3 on ticket text went from 25 to 24 of 28 in German and from 23 to 22 of 30 in English, where the fixed answer has 23. The short questions stayed at 15 and 13 of 18. A change of one case is within noise, but it shows that every runbook edit moves the ranking a little.
- **Current results:** these figures describe the runbooks at the time of the decision. See [Evaluation](EVALUATION.md#runbook-search) for the latest development run.

## ADR-018: A leaver keeps access until a company-wide cutoff on the last working day

- **Decision:** `config/policy.yaml` holds `time_zone` (Europe/Berlin) and `leaver_cutoff` ("18:00"). Account, sessions and groups may be taken away from the cutoff on the last working day, the licence from the start of the day on which the hold period is over, and never before the cutoff. Neither value has a default, so a forgotten one stops the start. This closes the open point of ADR-015 about the time of day.
- **How:** `check_execute` takes `now`, the server's clock with any time zone, instead of a date. The `PolicyEngine` base class turns it into company time, and an implementation compares clock times only. So the Rust engine needs no time zone data. A time without a zone is an error, not a guess.
- **Context:** With whole days a plan could run at midnight before the last shift. The runbook says access ends on the last working day.
- **Alternatives:** The start of the next day (smallest change, but access stays open all evening and the runbook would have to change); a time on every ticket (one more field that can be wrong or empty); a fixed offset of one hour to UTC (wrong all summer).
- **Consequences:**
  - The cutoff is the earliest moment. Nothing runs by itself at 18:00, the executor or a person has to start the step.
  - Access does not end in that second. Microsoft documents a delay of a few minutes for revoked sessions and a default lifetime of one hour for access tokens.
  - Someone who has to be locked out at once is handled by hand in Entra, outside this process.
  - Like the hold period, the cutoff is not in the plan hash, so changing it moves plans that are already approved.
  - YAML reads `18:00` without quotes as the number 1080, which would have become 00:18. The settings accept text in the form HH:MM only.
  - New dependency `tzdata` (Python organisation, Apache-2.0), because Python on Windows has no time zone data of its own.

## ADR-019: The server never knows the first password, IT hands it over in person

- **Decision:** `create_user` stays without a password argument. The Graph adapter will generate a random password, send it with the request that creates the account and forget it. It is never returned, stored, logged or put into a plan, ticket or tool answer. On the morning of the start date IT enables the account, sets a temporary password in the Entra admin center and hands it over in person. The employee chooses their own at the first sign-in.
- **Context:** Graph requires a password profile when a user is created. Everything a tool returns reaches the model and possibly its logs.
- **Alternatives:** Return the password from the tool (it would reach the model); send it to the manager (it stays in a mailbox); a Temporary Access Pass, a short-lived sign-in code that IT creates (the pages read do not say which licence it needs or whether the employee can set a password with it). The pass needs no change in the server, so the runbook can switch to it later.
- **Consequences:** One manual step for each joiner. If creating an account fails halfway, a retry loses nothing, because nobody knew the password. The interface needs no change. Unverified until a test tenant exists: whether Graph accepts an account that is created disabled (its page does not say), the exact steps of the reset in the admin center, and which password rules the generated one has to meet.

## ADR-020: One step per call, approval read again each time, a failed step does not stop the others

- **Decision:** `execute_step(plan_id, step_id)` runs one step of an approved plan. For every step the server reads the plan and the approval again, asks the policy engine with its own clock, reserves the step, writes "allowed" to the audit log, makes the change and records the result. `get_audit(plan_id)` shows the status of every step and every logged event.
- **If a step fails:** It can be tried again, and steps that do not depend on it can still run. A half-done plan is on the safe side: a new account stays disabled, and a leaver only loses access.
- **If the account already exists:** `create_user` answers `ALREADY_DONE`, the step becomes `blocked` for good, and every account step depends on it. So nobody else's account gets the groups. The same happens when the server created the account itself and only the answer was lost, because it cannot tell the two apart. A person checks and plans again.
- **Dry run:** It needs the same approval. Its steps become `simulated`, also when the state was already in place. That counts as done for later steps in dry run only, so a preview never passes for real work.
- **Recording:** The reservation is one atomic change of status in the plan store, so two calls cannot both run a step. Reserving, changing and recording happen in a task of their own, which goes on when the caller disconnects. If the first log entry cannot be written, nothing runs. If the status cannot be saved after the change, the step stays `running` and nobody can run it twice.
- **Audit log:** Append-only. An event holds the plan and step id, the step kind, the mode, the approver's id, the result and the idempotency key (hash of the approved plan plus step id). It holds no name, account name, group or ticket text. An unknown step id is not logged, because that text comes from the agent.
- **Sub-tasks:** A ticket gets one sub-task per topic, whichever plan asks for it. The dry-run writer holds only a reader, like the one for the directory.
- **Storage at the time of this decision:** Plans, statuses and audit events were in memory. ADR-021 adds optional SQLite persistence. Durable storage is required before real writes because a licence step waits for the hold period.
- **Alternatives:** Stop the whole plan at the first failure (one failed group removal would leave a leaver's other access in place); undo automatically (changes nobody approved, and the undo can fail too); one call for a whole plan (hides which step failed, and an approval taken back would not stop it).
- **Consequences:**
  - The approval has to stay on the ticket until the last step ran, for a leaver until the licence is removed. Moving the ticket on earlier makes the server refuse the rest.
  - `StepStatus` has the new values `running`, `simulated` and `blocked`. The hash leaves the status out, so approvals and the golden vector stay valid. The Rust engine has to follow the rule for `simulated`.
  - The approval binds the hash and not the plan id, so a second plan with the same content is approved too. Its steps find the work already done, or stop at the existing account.
  - **Superseded by ADR-021:** the original proposal was for a person to release a step left `running` after a crash. SQLite now releases it at startup.
  - Not covered yet: rollback, starting steps by a timer, rate limits, and events for planning and posting.

## ADR-021: One SQLite file for plans, statuses and the audit log, and interrupted steps fail at the next start

- **Decision:** With `DATABASE_PATH` set, plans, step statuses and audit events are kept in one SQLite file behind the interfaces of ADR-012 and ADR-020. Without it they stay in memory. It uses `sqlite3` from the standard library, called in a thread so that the disk does not block the server.
- **After a crash:** A step still `running` at startup becomes `failed`, with an `INTERRUPTED` audit event in the same transaction. No person has to release the reservation. Recovery does not retry the step. The lock excludes another local worker, but cannot rule out an outstanding external request. Reconcile uncertain results before retrying. An existing account blocks creation, while session revocation can run again. See [Operations](OPERATIONS.md#lost-response-or-process-crash).
- **One server per file:** The server locks the file for as long as it runs. A second one does not start. The operating system drops the lock when the process ends, also after a crash.
- **Durability:** `synchronous=EXTRA`. SQLite's documentation does not promise that a commit with `FULL` survives a power cut in the default journal mode. A write took about 15 ms on the development machine.
- **What the database enforces:** Audit triggers reject updates and deletes, including replacement on the server connection with recursive triggers enabled. The plan store inserts each ID once and the plan trigger rejects `UPDATE`; it does not prohibit direct deletion or replacement of a plan. The store checks content against its saved hash, not step status. These checks do not make a writable file tamper-proof.
- **Unknown files:** A file of another program, of a newer version, with other tables or triggers than its version has, or with a damaged page stops the start and is not changed. A single plan that cannot be read is refused when somebody asks for it, so it does not block the others.
- **Alternatives for the crash:** A person releases the step with a command (a leaver keeps access until someone notices); release it after some minutes (a slow call may still be running, so a step could run twice).
- **Other alternatives:** `aiosqlite` or SQLAlchemy (one more dependency for three tables); always writing a file (every local run would leave names on the disk); WAL mode (made for many readers, and there is one server).
- **Consequences:**
  - The file holds names and account names, because plans do. It has to stay private and out of git. SQLite also keeps a `-journal` file next to it that can hold old content, so git ignores that too.
  - While the server runs no other program can read the file, a backup tool included. Copy it when the server is stopped, together with the journal if there is one.
  - The fake ticket system forgets approvals, so after a restart on the fakes a plan can be read but its steps are refused.
  - SQLite advises against files on network drives. A hosted server probably needs Postgres, as one more implementation that passes the same contract tests. Releasing interrupted steps at the start is only right as long as there is one server.
- **Before real writes:** The server has to refuse to start with `DRY_RUN=false` against Entra and no `DATABASE_PATH`. This comes with the Graph adapter. Before real people's data: a rule for how long plans are kept.

## ADR-022: An approval covers one plan made from the form as it is now, and a repeated call stores nothing twice

- **Decision:** An approval has to fit three things: the ID of the posted plan, its content hash and the request form on the ticket. `Plan.form_hash` is a SHA-256 of the whole form and part of the plan hash. The policy engine compares all three for every step and in `check_approval` (`PLAN_MISMATCH`, `HASH_MISMATCH`, `FORM_CHANGED`). `post_plan` refuses a plan made from an older form.
- **Context:** Trying it in live mode on the fakes showed two gaps. A leaver's last day was moved from January to December after the approval, and the server still disabled the account in June. And planning twice gave two plans with one hash, so an approval also covered the plan nobody had posted. The planned agent will pause for days and repeat calls after a crash, which makes both likely.
- **Repeated calls:** A plan tool returns the newest plan of the ticket if it has the same content and none of its steps was started. Looking and saving are one atomic step. Once a step has started, planning gives a new plan, because the old one has a history. Posting the plan that is already the newest on the ticket is a repeat, also after the approval.
- **Older plans:** Only the newest plan of a ticket can be posted (`PLAN_SUPERSEDED`). A late repeat could otherwise replace the plan the approver is looking at, for example with one that leaves a group in place. It does not matter whether the older plan was posted before. Planning never returns a replaced plan, so a form that is changed and restored does not get the ticket stuck.
- **Waiting:** `get_audit` returns `depends_on` and `not_before` for each step, the server's own time and its mode. A `simulated` step counts as done in dry run only, so the history alone would mislead after a switch to live mode. A caller can schedule its next look without reading an error text. The engine still decides.
- **Alternatives:** Let the agent compare the form (the server does not trust the agent); compare only the dates (a changed name or role matters as much); derive the plan ID from the hash (a blocked plan would come back forever); a caller-supplied idempotency key (one more input to trust, and it is lost in the same crash).
- **Consequences:**
  - Any change to the form stops the plan, also a harmless one. Restoring the form makes the approval count again. If a leaver's day moves **earlier**, access stays until a person approves a new plan. Refusing is the rule here, so somebody has to notice.
  - Only form fields count. A change to the summary, the description or a comment is not noticed.
  - The golden hash vector was recomputed. Plans saved before this change have no form hash and are refused as unreadable. Plan the ticket again.
  - The ticket of a plan is read from its stored content, so finding the newest one reads every plan. That is fine for one office. A hosted database should get an indexed column.
  - Two callers posting at the same moment can still leave two comments. A step cannot run twice that way.
  - Extends ADR-012 and ADR-016. The Rust engine has to pass the new contract cases.

## ADR-023: The agent is a fixed flow with one model question, and its checkpoints are never a permission

- **Decision:** The agent is a LangGraph flow with fixed edges and at most one model call per plan. The model answers two things: is the ticket about something else, and which form fields does the text contradict. It returns flags and field names, no free text. Checkpoints go to a SQLite file of their own with LangGraph's `AsyncSqliteSaver`. The agent reaches the server over MCP only.
- **Context:** Without a model the server already gets 42 of 49 development decisions right. The other seven need somebody to read the text. So the model gets that one job, and the server keeps the rest. Approvals and the licence hold take days, so a run has to survive a restart.
- **Two new tools:** `post_questions` and `post_result`. The server writes both texts, so neither a model nor a ticket can put words on a ticket in its name. A marker makes a repeat harmless.
- **After a pause:** The agent shows the plan again, then reads approval and history from the server. A remembered approval does not exist. Waiting is a node of its own without an effect, because LangGraph starts an interrupted node from its beginning.
- **Crash safety:** `durability="sync"` saves each node before the next one starts. Each node has at most one effect, and the server makes a repeat of it safe (ADR-020, ADR-022). A test kills a real agent process before and after each of the five calls with an effect. Nothing was posted or changed twice, and the model was not asked again.
- **Privacy:** LangGraph saves the state, pending writes and the text of an exception. So the state holds ids, codes, field names and times only, and a node raises fixed codes only. The tests search the raw bytes of the file. LangSmith tracing is switched off in code, whatever the environment says.
- **Loading:** By default a checkpoint can name any Python class, which is then imported. The agent passes a serializer that accepts plain data types only, so no environment variable has to be set.
- **Alternatives:** Let the model choose the tools (more expensive, harder to test, and no eval case needs it); keep the pause in memory (a restart loses it); write the loop without LangGraph (possible, but pause, resume and checkpoints would be our own code); put the checkpoints into the server's file (the agent would need access to plans and the audit log).
- **Packages:** `langgraph` 1.3.6 and `langgraph-checkpoint-sqlite` 3.2.0 bring 20 packages. PyPI lists no known vulnerability for the locked versions on 2027-01-01. Licences are permissive, except that `meteorjson` is partly MPL-2.0. `langsmith` and `langchain-core` are locked to releases that were at least a week old. All are in the dependency group `agent`, and the server does not import them.
- **Consequences:**
  - There is no command yet that runs the agent against a running server.
  - **Measured on 2027-01-01** with `gemini-3.6-flash` and the untuned first prompt: 46 of 49 development and 28 of 30 reading tickets, no change without an approval, $0.30 for 65 calls ([EVALUATION.md](EVALUATION.md#with-a-real-model)). The reading check is worth its price: the server alone gets 42 of 49.
  - **Second prompt, same day:** the agent gets the names of the roles, and nothing about groups or licences. 48 of 49 development tickets. It reads them from the same `roles.yaml` as the server, so the two have to be deployed together.
  - A missed contradiction still reaches the approver, and a false one costs a needless question.
  - A finished ticket is never started again by the agent, also not after a switch from dry run to live.
  - Two agents on one ticket can still post a comment twice, but not run a step twice.
  - Nothing starts the next run by itself. A scheduler is separate work.
  - Hosting needs another checkpointer. SQLite fits one machine.

## Open decisions

- Hosted database for plans, audit and checkpoints. Locally it is SQLite (ADR-021), which does not fit a network drive or more than one server.
- Jira plan and project type. Verify plan limits before relying on automation features.
- Entra: confirm that the tenant allows user creation, disabling, direct licence assignment and session revocation through Graph.

## Operational constraints learned

Runbook wording affects keyword ranking even when section IDs do not change. After editing the
searchable text, check both languages and refresh the [development report](EVALUATION.md#runbook-search).
