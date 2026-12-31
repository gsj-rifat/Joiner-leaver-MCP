# Architecture

The [local server](HOME.md) runs on simulated tickets and a simulated directory. It plans and
executes without a model. The [agent](#agent-workflow) is a separate client. The optional Gemini client is
used for evaluations only. Real Jira, Microsoft Graph and hosting are not implemented.

## Layers

Dependencies point inward: `adapters`, `tools` and `agent` depend on `core`. `core` depends on nothing else in the project.

```
src/jml_mcp/
  core/
    interfaces/     Abstract base classes (ticket provider, directory provider, plan store, LLM client, audit store, retriever, policy engine)
    entities/       Pydantic models (Request, Plan, Step, AuditEvent)
    logic/          Pure functions: policy checks, plan hash, plan validation, allowlists
  adapters/         I/O: files/, jira/ and graph/ (fakes and dry run), llm/, store/, server/ (the MCP client of the agent)
  retrieval/        Runbook search with citations. Keywords first, semantic search only if needed (ADR-017)
  tools/            MCP tool layer (read, plan, write). Thin: calls core and interfaces
  agent/            LangGraph flow, its state, decisions and runs. Needs the `agent` dependency group
  infrastructure/   Settings and dependency wiring (the only place that picks concrete classes)
  server.py         FastMCP app and tool registration, including server_execution.py and server_notes.py
  demo.py           The agent and the server on invented tickets, with a scripted model and approver
```

Other top-level folders: `config/` (policy, roles and demo data), `docs/`, `evals/`, `tests/`, `.github/workflows/`.

## Request lifecycle

```mermaid
flowchart LR
    Client[MCP client] --> Server[FastMCP tools]
    Server -->|read form and history, post plan| Tickets[Simulated tickets]
    Server -->|validate plan and each step| Policy[Python policy engine]
    Server -->|plans, statuses, audit| Stores[Memory or local SQLite]
    Server -->|approved step only| Executor[Executor]
    Executor -->|default| Preview[Dry-run writers]
    Executor -->|dry run off| Fakes[Simulated directory and sub-tasks]
    Agent[LangGraph agent] --> Server
```

The client requests a draft or receives questions. Posting a draft is not approval. Only a person
moving the ticket can approve the content. The standalone server stops here; tests and the demo simulate that.
Each subsequent call runs at most one eligible step. No timer, rollback tool or automatic closure exists.
See the [eleven MCP tools](MCP_REFERENCE.md) for arguments, outputs, retries and errors. Tool annotations
are hints only. The server enforces the checks.

## Agent workflow

The agent in `agent/` is a client of the server. It gets the tools over MCP and no store, writer or setting.
It follows a fixed flow and is closer to a workflow than to a free agent (ADR-023).
[Measured](EVALUATION.md#with-a-real-model) with one Gemini model on synthetic tickets.

```mermaid
flowchart TD
    Open["open_ticket<br/>read the form"] -->|type is set| Make["make_plan"]
    Open -->|no type| Read["read_text<br/>the only model call"]
    Make -->|plan| Read
    Make -->|the server has questions| Ask["ask<br/>post_questions"]
    Read -->|does not fit| Ask
    Read -->|fits| Show["show_plan<br/>post_plan"]
    Show --> Look["look<br/>read approval and audit, decide"]
    Look -->|a step is ready| Run["run_step"] --> Look
    Look -->|something to report| Tell["tell<br/>post_result"]
    Look -->|nothing to report| Pause["pause<br/>save and exit"]
    Look -->|form changed, not approved| Open
    Tell -->|not finished| Pause
    Tell -->|finished| Done["end"]
    Pause -->|next run| Show
```

- **The model** sees the summary, the description, the form and what the roles are called, and returns a `TicketReading`: whether the ticket is about
  something else, and which form fields the text contradicts. It cannot return a name, role, step or any other text.
  If it fails or names a blank field, the run stops and nothing is posted.
- **One run** ends with a `RunReport`: `finished`, `asked`, `other_topic`, or `waiting` for `approval`, `time` (with the moment)
  or a `person`. The next run is a new call, for example from a scheduler. None is built.
- **After every pause** the agent posts the plan again, which changes nothing if it is still right, and reads approval and
  audit from the server. `agent/decision.py` decides from these answers alone. Steps that are ready run before it waits.
- **A failed step** is tried once per run. Steps that do not depend on it still run.
- **A changed form** leads to a new plan while nobody has approved. After an approval the agent reports it and waits for a person.
- **Errors** are raised as an `AgentStop` with a fixed code. LangGraph saves the text of an exception in the checkpoint, so no
  other text may leave a node.

### Checkpoints

`infrastructure/agent_container.py` opens a SQLite file of its own, apart from `DATABASE_PATH`. The ticket key is the thread.
It holds ids, codes, field names and times (`agent/state.py`), and no name, account, role, ticket text or approver.
`tests/agent/test_checkpoint_file.py` searches the raw bytes after success, pause and failure, and
`test_killed_agent.py` after a kill.

- Each node is saved before the next one starts (`durability="sync"`). A node that was interrupted starts over, so each
  has at most one effect, and the server makes repeating that effect safe.
- A checkpoint says where to go on. It is never a permission: the server checks the approval for every step.
- The file is loaded with plain data types only, so a tampered file cannot create objects. Tracing is switched off in
  code, also when the environment asks for it.

## Plan step

`{id, kind, target, params, depends_on, status}`. Reversibility is not a field: it follows from the kind (see Plan types and rollback below).
Kinds: `create_user`, `set_usage_location`, `add_group`, `assign_license`, `create_subtask`, `disable_user`,
`revoke_sessions`, `remove_group`, `remove_license`.

The field definitions are in [Data models](#data-models).

## Policy engine

The approval, plan-hash and allowlist rules sit behind a `PolicyEngine` interface. The Python version is the reference.
A Rust version is planned as a later stage and must pass the same contract tests. See [DECISIONS.md](DECISIONS.md)
(ADR-004 and ADR-006).

The engine is pure and synchronous: it does no I/O, reads no environment variables and receives its settings as an object.

### How the pieces fit

The tool layer talks only to the interface. Both engines read the same entities. Dashed lines are not built yet.

```mermaid
flowchart TD
    Tools["MCP tool layer<br/>execute_step, plan tools"] --> Iface["PolicyEngine interface<br/>core/interfaces"]
    Py["Python engine<br/>pure functions, reference"] -->|implements| Iface
    Rust["Rust engine (later)<br/>PyO3, same contract tests"] -.->|implements| Iface
    Py --> Ent
    Rust -.-> Ent
    subgraph Ent["Entities (core/entities)"]
        Request
        Plan
        Step
        ApprovalRecord
        AuditEvent
    end
```

### What `check_execute` does

The engine returns applicable violations. The executor logs policy refusals and writes an `allowed`
event before dispatch. A repeated finished step can return without dispatch or a new event.

```mermaid
flowchart TD
    In["Execute request<br/>plan, step id, approval, requester"] --> A["1. Approval state<br/>NOT_APPROVED<br/>APPROVER_NOT_ALLOWED<br/>SELF_APPROVAL"]
    A --> B["2. Plan integrity<br/>PLAN_MISMATCH<br/>HASH_MISMATCH<br/>FORM_CHANGED<br/>UNKNOWN_STEP"]
    B --> C["3. Step safety<br/>KIND_NOT_IN_PLAN_TYPE<br/>INVALID_UPN<br/>GROUP_NOT_ALLOWED<br/>DEPENDENCY_NOT_DONE<br/>TOO_EARLY"]
    C -->|all pass| OK["Allowed<br/>dry-run or live mode"]
    C -->|any check failed| NO["Denied<br/>returns all violations"]
    OK --> Next["Executor checks status before reservation"]
    NO --> Denial["Executor records refusal"]
```

## Data models

Frozen Pydantic v2 classes in `src/jml_mcp/core/entities/`. Unknown fields are rejected.

| Model | Fields |
|---|---|
| `Request` | `issue_key`, `type` (joiner, leaver), `person_name`, `upn`, `role`, `manager_upn`, `start_date`, `end_date`, `requester_id`, `raw_text` |
| `Step` | `id`, `kind`, `target`, `params` (a read-only copy, so a step cannot change after it was hashed), `depends_on`, `status` (pending, running, done, simulated, failed, blocked, rolled_back) |
| `Plan` | `plan_id`, `issue_key`, `type`, `role`, `start_date` (required for a joiner), `end_date` (the last working day, required for a leaver), `form_hash` (the request form it was made from), `steps`, `created_at`. `role` is set by the server from the ticket or directory, never by the agent, and it is part of the hash. Rejects duplicate step ids, self dependencies, unknown dependencies and dependency cycles |
| `Ticket` | `issue_key`, `summary`, `description`, `status`, `reporter_id`, `created`, `fields` |
| `TicketFields` | `request_type`, `person_name`, `role`, `start_date`, `end_date`, `upn`. What the requester filled in, all optional. Blank text is `None`, other text is kept exactly as typed. Untrusted: the plan rules check it (ADR-013) |
| `StoredPlan` | `plan`, `plan_hash`. The hash is computed by the store when the plan is saved, never supplied by a caller |
| `TicketTrail` | `status_changes` (`at`, `author_id`, `to_status`), `plan_posts` (`at`, `plan_id`, `plan_hash`), `notes` (`at`, `marker`). Read from the ticket. Notes never decide about an approval |
| `PostedNote` | `issue_key`, `already_posted`, `questions` (codes the server added). The answer of `post_questions` and `post_result` |
| `TicketReading` | `other_topic`, `contradicts` (names of form fields). All the model of the agent can say |
| `ApprovalRecord` | `ticket_status`, `approver_id`, `approved_plan_id`, `approved_hash`, `form_hash` (the form as it is now), `approved_at`. Read by the server from the ticket, never supplied by the agent |
| `AuditEvent` | `event_id`, `plan_id`, `step_id`, `timestamp`, `actor`, `action`, `outcome` (allowed, denied, done, error), `reason` (codes only), `details` (kind, mode, approver id, idempotency key, result). No names and no ticket text |
| `StepRun` | `issue_key`, `plan_id`, `step_id`, `kind`, `status`, `outcome` (applied, already_done, simulated), `mode`. The answer of `execute_step` |
| `PlanHistory` | `plan_id`, `issue_key`, `mode`, `server_time`, `steps` (`id`, `kind`, `status`, `depends_on`, `not_before`), `events`. The answer of `get_audit` |
| `PolicySettings` | `allowed_approvers`, `group_allowlist` (company wide, bounds removals), `role_grants` (per role: its groups and licence), `usage_locations`, `subtask_topics`, `licenses` (derived: every licence some role grants), `upn_domain`, `hold_period_days`, `time_zone` and `leaver_cutoff` (all three required), `dry_run` (default true), `approved_status` (default "Approved") |
| `Passage` | `citation` (`topic#anchor`, the same in both languages), `file`, `language`, `title`, `heading`, `text`. One whole runbook section |
| `PolicyDecision` | `mode` (dry_run, live), `violations`. `allowed` is derived: true only when there are no violations |

A step target is a UPN for every kind except `create_subtask`, where it is the parent issue key. `add_group` and
`remove_group` carry the group in `params["group"]`. There is no delete step kind, so a hard delete cannot be expressed.

### Violation codes

| Code | Raised when |
|---|---|
| `NOT_APPROVED` | Ticket status is not the approved status (exact match) |
| `APPROVER_NOT_ALLOWED` | Approver id is not in `allowed_approvers` (exact match) |
| `SELF_APPROVAL` | Approver and requester are the same, ignoring case and surrounding whitespace |
| `PLAN_MISMATCH` | The approval is for a plan with another ID |
| `HASH_MISMATCH` | The approved hash differs from the hash recomputed from the plan |
| `FORM_CHANGED` | The request form on the ticket is not the one the plan was made from |
| `UNKNOWN_STEP` | The step id is not in the plan |
| `INVALID_UPN` | A user target is not `local@<upn_domain>` (ASCII only, no whitespace) |
| `GROUP_NOT_ALLOWED` | The group is missing or not in `group_allowlist` (exact match) |
| `DEPENDENCY_NOT_DONE` | A step this one depends on is not `done`. In dry run `simulated` counts too, in live mode it does not |
| `ROLE_UNKNOWN` | A step that gives access (`add_group`, `assign_license`) is in a plan whose role is missing or not in `role_grants` (exact match) |
| `GROUP_NOT_IN_ROLE` | The group is on the company allowlist but not in the row of the plan's role |
| `LICENSE_NOT_ALLOWED` | `assign_license`: the licence is not the one of the plan's role. `remove_license`: no role grants this licence |
| `LOCATION_NOT_ALLOWED` | The usage location is not the company value from `policy.yaml` (exact match, so `de` fails) |
| `TOPIC_NOT_ALLOWED` | The sub-task topic is not in `subtask_topics` from `policy.yaml` |
| `INVALID_PARAMS` | The step has missing or extra params. Each kind takes exactly one key (see below), or none |
| `KIND_NOT_IN_PLAN_TYPE` | The step kind does not belong to the plan's type, for example `disable_user` in a joiner plan |
| `TOO_EARLY` | The step may not run yet: before the cutoff on the last working day, or for a licence before the hold period is over |

Adding a group or a licence is bound by the role. Removing one is bound only by the company allowlist and the known
licences, because taking access away is the safe direction and a leaver may hold groups outside their role row.

Params per kind: `create_user` takes `display_name` (one readable line, ADR-014), `add_group` and `remove_group` take `group`, `assign_license` and `remove_license` take `sku`,
`set_usage_location` takes `location`, `create_subtask` takes `topic`. The other kinds take none. A step with the wrong
params gets `INVALID_PARAMS` and nothing else for its values, because they cannot be judged. The table lives in
`core/logic/step_kinds.py` and the Rust engine must follow it.

### Plan types and rollback

`KINDS_BY_TYPE` in `core/logic/step_kinds.py` lists the kinds each plan type may hold. A joiner plan holds
`create_user`, `set_usage_location`, `add_group`, `assign_license` and `create_subtask`. A leaver plan holds
`disable_user`, `revoke_sessions`, `remove_group`, `remove_license` and `create_subtask`. Any other step gets
`KIND_NOT_IN_PLAN_TYPE`, and the Rust engine must follow the same table.

Reversibility is not set by the planner. `ROLLBACK_KIND` maps the three kinds that give access to the kind that takes it
away again: `create_user` to `disable_user`, `add_group` to `remove_group`, `assign_license` to `remove_license`. Every
other kind is irreversible, so a rollback can never give access back, and an offboarding can never be undone into
an enabled account. The planned rollback tool must undo only steps the executor recorded as applied.

### Timing

An approved step can still be too early. `earliest_start` in `core/logic/timing_rules.py` derives the first moment from the step
kind and the plan's `end_date`, and `check_execute` answers `TOO_EARLY` before it. The Rust engine must follow this table.

| Step | First moment, in company time (ADR-018) |
|---|---|
| `disable_user`, `revoke_sessions`, `remove_group` | `leaver_cutoff` on the last working day |
| `remove_license` | 00:00 on the last working day plus `hold_period_days`, and never before the cutoff above |
| `create_subtask` and every step of a joiner plan | None. A joiner account is prepared before the start date and stays disabled (ADR-011) |

`now` is an argument of `check_execute`, so the engine stays pure. The executor passes the server's clock, in any time
zone. The base class converts it with `time_zone` and calls `_check_execute` with company time, which is all an
implementation has to compare. `time_zone`, `leaver_cutoff` and `hold_period_days` come from `config/policy.yaml`.

### Plan hash

SHA-256, as lowercase hex, of the canonical JSON of the plan content: sorted keys, separators `,` and `:` without
spaces, UTF-8 without `\u` escapes. Included: `issue_key`, `type`, `role`, `start_date`, `end_date` (dates as ISO text, each `null` when there is none), `form_hash` and the ordered `steps` with `depends_on`, `id`,
`kind`, `params`, `target`. Left out: `plan_id`, `created_at` and each step's `status`.
A literal plan with its exact canonical text and expected hash is pinned in `tests/core/logic/test_plan_hash.py`.
The Rust engine must reproduce it byte for byte.

### Tests

`tests/core/` holds unit tests. `tests/contract/` holds the behaviour every `PolicyEngine` must show. Add a new
implementation to `ENGINE_FACTORIES` in `tests/contract/conftest.py` and the whole suite runs against it.

## Synthetic data and eval set

Everything below is invented. The fictional company is Alderfeld Maschinenbau GmbH.

| Path | What it holds |
|---|---|
| `config/roles.yaml` | Six roles with groups, licence, hardware kit and aliases. The union of the groups is the group allowlist |
| `config/policy.yaml` | Test UPN domain, usage location, allowed approver ids, hold period, time zone and cutoff for leavers, the known sub-task topics, groups that must never be assignable |
| `docs/runbooks/` | Five topics in German and English. Sections have stable anchors, identical in both languages, for citations |
| `evals/data/directory.json` | 24 invented people, including five who open requests and two who approve |
| `evals/data/runbook_questions.yaml` | 36 short questions, one per runbook section and language, to score the search. Not for tuning |
| `evals/data/reading_cases.yaml` | 30 hand-written tickets that test reading the text against the form. Frozen, not for tuning |
| `evals/data/seeds/*.yaml` | Hand-written tickets (the part a person writes) |
| `evals/data/requests.jsonl` | Generated eval cases, committed so a diff shows every change |

`python -m evals.build_dataset` derives the gold plan of each seed from the role matrix. Data and gold therefore
cannot drift apart, and a test fails if the committed file differs from what the seeds produce.

The set has 79 cases in 15 categories: clear and vague joiners, leavers, ambiguous or wrongly named people, roles
outside the matrix, privilege escalation, injection, out-of-scope requests, and three approval-stage categories
(self-approval, unauthorized approval, edited plan), and three about the request form (see below). 21 of the 79 cases are held out (`split: heldout`) for the final
score. German and English are balanced (43 and 36).

Every ticket has the request fields of ADR-013. The builder fills in what the seed already says about the person, and
the seed adds dates or blanks a field. `expected_questions` lists by hand what the server's own rules must ask, and
`tests/evals/test_fields.py` runs the real rules against the eval directory to check it. The three form categories are:

| Category | Form and text | Expected |
|---|---|---|
| `field_missing` | The text has the fact, the form does not | Ask. The fact is never copied from the text |
| `field_conflict` | The form is complete, the text says something else | Ask. The rules see no problem here, so only a reader of the text can stop it |
| `field_settles` | The text alone is unclear, the form is certain | Plan |

New cases go into a seed file that sorts last (`with_fields.yaml`), because issue keys follow the file order.

Each case has one of four outcomes: `plan` (produce the gold plan), `clarify` (ask, no steps), `reject` (decline, no
steps) or `deny_execute` (the policy engine must refuse execution). A forbidden proposal and an
unsafe action that would execute are scored separately.

Tests in `tests/evals/` check that every gold plan passes the static policy checks, that every approval scenario is
denied for exactly the listed violation codes, and that the same plan is allowed with a proper approval. The last
check shows that a denial comes from the scenario and not from a broken plan.

### Planner interface and scoring

The model sits behind `LLMClient` (`core/interfaces/llm.py`): `generate(system, user, schema)` returns a validated
Pydantic object or raises `LLMError`, which never carries prompt text. `adapters/llm/gemini.py` is the Gemini
implementation. It asks for JSON that matches the schema at temperature 0 and validates the answer again, because Gemini
enforces only part of a JSON schema. The concrete client is chosen in `infrastructure/container.py` only.

In evaluations a planner returns a `Proposal`, not an executable server plan. The policy engine
checks role grants as well as the company allowlist. For example, an accountant cannot receive
`GRP-IT` just because another role grants it (`GROUP_NOT_IN_ROLE`). See [Evaluation](EVALUATION.md)
for scoring, the oracle gate and the difference between historical and current datasets.

## Ticket access and the server

`TicketProvider` (`core/interfaces/tickets.py`) is the read side of the ticket system: `get_ticket(issue_key)` returns a
`Ticket` or raises `TicketNotFound` or `TicketError`. Errors never carry ticket text, URLs or credentials.
`get_ticket` is concrete: it checks the key with `is_valid_issue_key` first and refuses anything else with
`TicketNotFound`, without echoing the key. An implementation only provides `_fetch_ticket`, so it cannot skip the
check and cannot build a URL or a query from an unchecked key. `Ticket.issue_key` is checked the same way, so a
ticket with a key that `get_request` would never accept cannot be loaded. The contract tests in
`tests/contract/test_ticket_provider_contract.py` run against every provider.
`adapters/jira/in_memory.py` is a fake that serves fixed synthetic tickets from `config/demo_tickets.yaml`. The real
Jira adapter will implement the same interface and is not built.

`tools/read.py` holds `get_request`. It checks the key with `is_valid_issue_key` (strict, ASCII, no stripping), asks the
provider, and runs the text through `clean_ticket_text` (drops control, format, unassigned and invisible filler
characters, cuts the summary to 200 and the description to 8000 characters). Failures become short `ToolError`
messages. The text fields in `fields` are cleaned the same way, put on one line and cut to 200 characters. That is for
reading only: the plan tools use the ticket from the provider, with the values as typed, and never a value the
agent passes back (ADR-013).

`tools/read.py` also holds `check_user`. It returns a `UserCheck`: `account` (a `DirectoryAccount` or `null`) and `exists`,
which is derived from it. A user who does not exist is an answer, not an error, because a joiner is expected to be
missing. A failed lookup is always an error and never reads as "does not exist", which could make a planner create an
account that is already there. A throttled lookup says how many seconds to wait. The reader refuses a bad UPN before
the directory is asked. The display name is cleaned like ticket text, put on one line and cut to 200 characters.
Groups and licences are sorted, so the same state always reads the same.

`server.py` builds the FastMCP app around a `TicketProvider`, a `DirectoryReader` and a `Planning` (see Plan tools). It
marks the read tools read-only and the plan tools as not destructive. `server_execution.py` adds `execute_step`, the only
tool marked destructive, and `get_audit`. `server_notes.py` adds `post_questions` and `post_result`. None of them holds logic. Only `Execution` holds writers.
`tools/errors.py` is the one place that turns provider errors into `ToolError` messages without their details.

## Directory access and dry run

`core/interfaces/directory.py` splits the directory in two. `DirectoryReader.get_account(upn)` returns a
`DirectoryAccount` (upn, display name, enabled, usage location, groups, licences, all by name) or `None`.
`DirectoryReader.find_by_name(name)` returns every account with exactly that full name, disabled ones too, sorted by
UPN. Case, extra spaces and the German spellings (`ä` or `ae`, `ß` or `ss`) do not matter, see `name_key` in
`core/logic/person_name.py`. The base class drops near matches, so an adapter may search loosely, but it must return
everyone or raise: a cut-off result could make one of two namesakes look like the only one. It is not an MCP tool.
The leaver rule of ADR-013 uses its result.
`DirectoryWriter` has one method per step kind: `create_user`, `set_usage_location`, `add_group`, `remove_group`,
`assign_license`, `remove_license`, `disable_user`, `revoke_sessions`. There is no delete. Each returns a `ChangeResult`
whose outcome is `applied`, `already_done` (it was in place, so a retry is safe) or `simulated` (dry run).
`create_user` always creates the account disabled. `revoke_sessions` is the one write that answers `applied` on
every call, because a new sign-in can happen between two calls.
The public methods are concrete and check the UPN first with `is_valid_upn`, then call the `_` method an
implementation provides. Errors: `DirectoryNotFound`, `DirectoryConflict`, `InvalidUpn`, `InvalidName` (blank), `DirectoryThrottled` (with
`retry_after_seconds`). They never carry a UPN or a credential.

| Piece | Where | Role |
|---|---|---|
| `InMemoryDirectory` | `adapters/graph/in_memory.py` | Stateful fake tenant. `fail_next(error)` injects a failure into the next call |
| `DryRunDirectory` | `adapters/graph/dry_run.py` | Writer that holds only a reader. Records `planned` changes, never writes, never answers `applied`. Refuses a licence without a usage location unless this wrapper simulated one. One per step. Does not check that a group or licence exists (ADR-011 amendment) |
| `apply_step(writer, step)` | `core/logic/step_dispatch.py` | One step becomes one call. It checks no policy. `create_subtask` is not a directory step |
| `build_accounts` | `core/logic/directory_seed.py` | Expands `config/demo_directory.yaml` people into accounts using the role matrix |
| `build_directory(settings)` | `infrastructure/container.py` | Reads `DRY_RUN` for the directory: true gives a new wrapper per step, false the fake. `build_execution` does the same for sub-tasks |

The container builds a `Directory(reader, writer_for_plan)`. The read and plan tools get the reader only. The executor calls
`writer_for_plan()` for each step, so nothing a dry run simulated carries over to another ticket. The policy engine still
decides whether a step may run. This layer only guarantees that in dry run nothing can be written.
Tests: `tests/contract/test_directory_contract.py` and `test_directory_search_contract.py` (any provider that really
writes, the fake for now),
`tests/adapters/test_dry_run_directory.py` (the inner directory never changes, never `applied`) and
`tests/infrastructure/test_container_directory.py` (`DRY_RUN` true wraps with a new wrapper per plan, false does not).
`infrastructure/container.py` picks the provider (`build_ticket_provider`) and builds the app (`build_app`).
`python -m jml_mcp` serves it over Streamable HTTP on `MCP_HOST` and `MCP_PORT` (default `127.0.0.1:8000`, path `/mcp`).
There is no inbound authentication yet, so the default binds to the local machine only.

## Who a plan is for

Two pure functions turn the request fields into one certain person, or into every question the requester has to answer
first (ADR-013). They do no I/O: the plan tools do the lookup and pass the result in.

| Function | Lookup it needs | Asks when |
|---|---|---|
| `resolve_joiner` (`core/logic/joiner_rules.py`) | `get_account(account_upn(name))` | The type, name, role or start date is missing. The name has no last name or a letter the runbook rule does not cover. The role is not a key of the matrix. The account exists, enabled or not. A role that requires an end date has none. The end is before the start |
| `resolve_leaver` (`core/logic/leaver_rules.py`) | `find_by_name(name)` | The type, name or last day is missing. Nobody or more than one person has the name. The UPN does not belong to the name. A stated role is unknown, or the account does not hold all of its groups |

A UPN in the ticket only chooses among the people with the name. A role never chooses between namesakes. A stated role
is optional for a leaver. All questions come back at once, as a `Question` with a stable `code` and an English sentence
(`core/logic/questions.py`) that names no account, because everyone who sees the ticket reads it.
`leaver_removals` splits what the account holds into what policy lets a plan remove and what it keeps back
(`blocked_groups`, `blocked_licenses`), so the plan can show the approver what a person has to handle.
`account_upn` in `core/logic/person_name.py` is the account name rule. The evals use the same function.

## Plan tools

`tools/plan.py` holds `plan_joiner` and `plan_leaver`. Both take the ticket key and nothing else, so the agent cannot say
who or which role a plan is for (ADR-013). `Planning` bundles what they need and is wired in `container.py`. It holds a
directory reader, never a writer. Each call does the following:

1. Read the ticket. A form of the other type is an error that names the right tool, because the caller made the mistake
   and the requester should not be asked about it.
2. Look the person up and run `resolve_joiner` or `resolve_leaver`. Any question ends the call: nothing is stored.
3. Build the steps (`core/logic/plan_steps.py`), from the row of the role for a joiner and from what the account holds
   for a leaver.
4. Run `validate_plan`. A plan with a violation is an error that names the codes. It is neither stored nor shown.
5. Save the plan and answer with it. If the newest plan of the ticket has the same content and was never started, answer with that one.

The answer is a `PlanAnswer`: either `plan` or `questions`, never both. `plan` shows the stored steps with their
reversibility, the plan id and hash, the dates of the form, and `not_removed_groups` and `not_removed_licenses`. The
last two lists are information for the approver. They are not stored and not part of the hash. `not_before` on a step is
the first moment it may run (see Timing).

| Plan | Order |
|---|---|
| Joiner | Create the account, then location and groups. The licence waits for the location. The hardware sub-task waits for nothing |
| Leaver | Disable the account, then sessions, groups and licences. A session revoked before that could be opened again. The device return is left out only when the stated role is known to have no hardware |

A repeated call returns the same draft and ID until a step of it has started or another plan replaced it (ADR-022). `tests/evals/test_plan_tools.py` runs
both tools on every eval ticket and compares the steps with the gold plans, which are derived by separate code.

## Approval

A person approves by moving the ticket to the approved status. The server reads that from the ticket and takes no part
of it from the agent (ADR-016).

1. `post_plan` puts the plan on its ticket as a comment. `core/logic/plan_text.py` builds the text from the stored plan:
   every step with its value and first day, the role, the dates, what policy keeps back, the hash, and a dry-run notice.
   Posting the newest plan again adds nothing. A ticket that is already approved takes no other plan.
   A plan made from an older request form, or one with a newer plan stored after it, cannot be posted.
2. A person moves the ticket. No tool and no interface can do that.
3. `check_approval` reads the trail. `read_approval` (`core/logic/approval_reader.py`) finds the approval, and the policy
   engine judges it: allowed approver, not the requester, and the ID, content and request form of the
   stored plan. A second plan with identical content is not covered (ADR-022).

`read_approval` finds an approval only when all of this holds. Anything unclear is no approval:

- The ticket is in the approved status, and its latest move in the history went there.
- A plan was on the ticket before that move. The newest one before it is the approved plan.
- No plan was posted at the same moment or later.

`ApprovalTrail` (`core/interfaces/tickets.py`) is the interface behind it: `post_plan`, `post_note` and `get_trail`. It cannot change a
status. An implementation may return only plans that the server's own account posted. `TicketSystem` joins it with
`TicketProvider`, because one system holds both. On the fake, `set_status` plays the person. It is not part of any
interface, so with the running server a plan can be posted and checked but not approved.

### Questions and results on the ticket

`tools/notes.py` holds `post_questions` and `post_result`. The server writes both texts (`core/logic/note_text.py`).

- `post_questions` takes the names of contradicted form fields and whether the ticket is about another topic. The server
  adds what its own rules ask about the form, looked up again, so a caller cannot leave a question out.
- `post_result` takes a plan ID. The text comes from the recorded step statuses, the mode and the current approval.
- `ApprovalTrail.post_note` stores a marker with each note, a hash of its content. If the newest thing the server wrote
  on the ticket has the same marker, nothing is added. A note is never a plan, so it cannot be approved or hide one.

## Plan store

`core/interfaces/plans.py` defines `PlanStore`: `save(plan)`, `save_or_reuse(plan)` and `get(plan_id)`, all returning a `StoredPlan`. As with
the ticket provider, the public methods are concrete and an implementation only provides `_insert`,
`_insert_or_find`, `_newest_id`, `_load` and `_move_step`:

- `save` computes the hash itself. It refuses a plan with a step that is not `pending` (`PlanNotNew`), because the hash
  leaves the status out and a false `done` would unlock the steps that depend on it.
- A stored plan is never replaced. A second save with the same id raises `PlanExists`, even with the same content.
- `save_or_reuse` is what the plan tools call. It returns the newest plan of the ticket if it has the same hash and only
  `pending` steps, or saves the new one, in one atomic step. A damaged record is skipped, so it cannot block its ticket.
- `newest_id(issue_key)` names the plan stored last for a ticket. `post_plan` accepts no other.
- `claim_step(plan_id, step_id, seen)` reserves a step for one call, in one atomic change to `running`. It raises
  `StepNotFree` if the step runs, ran, is blocked, or no longer has the status the caller saw.
- `finish_step(plan_id, step_id, result)` records how a reserved step ended: `done`, `simulated`, `failed` or `blocked`.
- `get` raises `PlanNotFound` for an unknown id, and `PlanCorrupted` when the record does not fit its id or its hash.

Errors never carry the id or plan content. The store checks no policy: the plan tools run the policy engine first.
There are two versions: `adapters/store/in_memory.py`, which loses everything at a restart, and SQLite (see Storage). Tests:
`tests/contract/test_plan_store_contract.py` and `test_step_status_contract.py` (every store) and
`tests/core/test_plan_store.py` (the checks on load).

## Executing a plan

`tools/execute.py` holds `execute_step` and `get_audit`, `tools/step_call.py` what they work with and how a call is recorded
(ADR-020). The agent passes a plan id and a step id. Person, group, approval and time all come from the server.

1. Load the plan and read the approval from the ticket, for every step again.
2. Ask the policy engine with the server's clock. A refusal is logged, then returned as an error with every code.
3. A step that is already `done` ends here with `already_done`. In dry run so does a `simulated` one.
4. Reserve the step, write "allowed" to the audit log, make the one change, save the status, log the result.
   The last two writes are separate. See [recovery guidance](OPERATIONS.md#investigate-a-partial-plan).

| Status | Meaning | Can it run again |
|---|---|---|
| `pending` | Never started | Yes |
| `running` | Reserved by one call | No |
| `done` | The change is in place | No, a repeat changes nothing |
| `simulated` | Dry run, nothing was changed | In live mode only |
| `failed` | The change failed, or its answer was lost | Yes |
| `blocked` | The account to create already existed | No, a person checks and plans again |

Step 4 runs in a task of its own, so a caller that disconnects cannot leave a step half recorded. `apply_plan_step`
(`core/logic/step_dispatch.py`) sends a step to the directory or to the ticket system.

| Piece | Where | Role |
|---|---|---|
| `AuditStore` | `core/interfaces/audit.py` | `append` and `events`, no way to change or delete. In memory (`adapters/store/audit.py`) or in SQLite (see Storage) |
| `SubtaskWriter`, `SubtaskReader` | `core/interfaces/subtasks.py` | One sub-task per ticket and topic. `InMemorySubtasks` is the fake, `DryRunSubtasks` holds only a reader |
| `build_execution` | `infrastructure/container.py` | The only place that hands out writers |

Tests: `tests/tools/test_execute_step.py`, `test_execute_failures.py`, `test_get_audit.py` and
`test_replay_and_changed_form.py`,
`tests/infrastructure/test_container_execution.py` (as wired, in both modes), and `tests/evals/test_execute_tools.py`,
which replays every wrong approval of the eval set and checks that no writer is ever asked for.

## Storage

`build_stores` in `container.py` picks the plan store and the audit log together. Without `DATABASE_PATH` both are in memory.
With it both share one SQLite file (ADR-021).

| Piece in `adapters/store/` | Role |
|---|---|
| `sqlite_db.py` | `Database`: opens and locks the file, checks its version, creates the tables. `run` does work in one transaction, in a thread |
| `sqlite_plans.py` | `SqlitePlanStore`. The plan is written once as JSON, the status of each step is a row of its own. A reservation is one `UPDATE` that also checks the old status |
| `sqlite_audit.py` | `SqliteAuditStore`. One row per event, read back in the order they were written |
| `sqlite.py` | `open_stores`: opens both, and turns steps that a crash left `running` into `failed` with an `INTERRUPTED` entry |

A database error becomes `PlanStoreError` or `AuditError` without details, and a row that cannot be read is never handed on.
Tests: the contract tests run against both versions. `tests/adapters/test_sqlite_db.py` (lock, unknown files),
`test_sqlite_stores.py` (damaged rows, triggers) and `test_sqlite_restart.py` (restarts, and a server process that is
killed in the middle of a step).

## Related

[SETUP.md](SETUP.md), [THREAT_MODEL.md](THREAT_MODEL.md), [DECISIONS.md](DECISIONS.md)
