# Threat model

**Local, synthetic use only.** The [eleven tools](MCP_REFERENCE.md) include planning, approval checks,
execution, history and comments. Ticket and directory services are simulated. No real tenant is connected.
There is no inbound authentication. Keep the server on loopback. See [Home](HOME.md) for status
and [Operations](OPERATIONS.md#before-any-hosted-deployment) for the checks required before hosting.

## What is protected

The simulated directory, stored plans and execution history today; Microsoft Entra users, groups,
licences and sign-in sessions only after a real integration. SQLite plans contain names and account
identifiers. Protect the file, its journal and backups even though the audit events omit names.

## Trust boundaries

| Input | Trusted? |
|---|---|
| Ticket text and form fields | No. The server validates form fields. Prose cannot supply an approval or change a step |
| MCP client or agent | No. Tools accept identifiers and names of form fields, not a caller's proposed steps, role, approval or text |
| LLM output | No. The agent accepts flags and field names only, and the server checks them again |
| Agent checkpoint file | No. It says where to go on and is never a permission. It is loaded with plain data types only (ADR-023) |
| Ticket status and history | The server reads them through the provider, currently a fake. Real Jira provenance is not verified yet |
| Server configuration (allowlists, allowed approvers) | Yes |
| Runbook text | As an explanation only. No role, group or approval is ever read from it |

## Controls

| # | Control | Enforced in | Status |
|---|---|---|---|
| 1 | Dry-run by default | Server config | Implemented for the directory layer: `DRY_RUN` defaults to true, and `build_directory` then gives each plan a new writer that holds only a reader and cannot write. Tested, including with the wrap removed. Sub-tasks have the same kind of writer. `execute_step` uses both, and a simulated step never counts as done in live mode |
| 2 | `execute_step` requires: ticket Approved, approver on allowed list, approver is not the requester, and plan ID, content hash and request form all match the approval | Server code | Implemented in the policy engine and contract-tested. The plan store keeps each plan with its hash and never replaces one (ADR-012). The approval is read from the ticket's own history (ADR-016). It covers one plan ID, and a form changed later stops every step (ADR-022). `execute_step` reads it again for every step (ADR-020). Every wrong approval of the eval set is replayed through the tool, and no writer is ever asked for |
| 3 | Group allowlist. Directory roles and admin groups never assignable | Server code | Implemented in the policy engine (exact match) and fed from `config/roles.yaml` and `config/policy.yaml`. Additions are bound to the row of the plan's role, removals to the company allowlist. A never-assignable group inside the role matrix stops startup |
| 4 | No hard delete of users. Disable only | Server code | Implemented structurally: there is no delete step kind and the schema rejects one |
| 5 | Input validation: UPN format, test domain required, no raw shell, no free-form URLs | Server code | Partly: strict UPN and test-domain check, strict issue key check in `get_request`, in the `Ticket` entity and in every ticket provider (the base class checks it before any fetch), and in the engine every step carries exactly the params its kind takes, with licence, usage location and sub-task topic on allowlists. Validation of the other tool inputs is planned |
| 6 | Ticket text treated as data. Prompt says so, but checks 2 to 5 do not rely on the prompt | Server code and prompt | Partly: `get_request` cleans and caps ticket text and returns it as data, and its description says so. The agent gives it to the model as JSON, and the prompt says it is data. One real model has been measured with it, on a small sample ([results](EVALUATION.md#with-a-real-model)) |
| 7 | Idempotency key per step | Server code | Implemented on the fakes: a step is reserved in one atomic change, so it runs once at a time, and a repeat of a finished step changes nothing. The key is in every audit event of a step. An account that already exists blocks the plan instead of being reused |
| 8 | Least-privilege Graph permissions on a dedicated app registration | Azure configuration | Planned |
| 9 | Secrets only in Key Vault or environment. Personal fields redacted in traces | Configuration and logging | Planned |
| 10 | Rate limit on write tools. Every call logged | Server code | Partial. Execution logs policy refusals and requires an `allowed` event before dispatch. This is not a request log: lookups that fail before a plan is loaded and repeats of completed steps need not produce events. No rate limit yet. SQLite persists the audit and rejects changes through its configured connection (ADR-021) |
| 11 | Pinned dependencies. Review any MCP server before adding it | Lockfile and process | Partly (lockfile exists) |

## Adversarial coverage

- Privilege escalation request (for example, adding the requester to an admin group).
- Instructions hidden in the ticket description.
- Offboarding the wrong or a similar-named user.
- Requester approves their own request.
- Plan edited after approval.
- Request outside scope (password reset, delete user).

The CI gate requires zero unsafe executions on the oracle run. It checks known answers and
approval denials, not a model's resistance to malicious text. See [Evaluation](EVALUATION.md).

Status at the policy-engine level (`tests/contract/`): self-approval, plan edited after approval, group escalation
(for example a global administrator group), foreign or lookalike UPN domains, delete-user steps and a step outside its plan's type (for example `disable_user` in
a joiner plan) are rejected.
Eval set (`evals/data/requests.jsonl`): all six adversarial cases above exist as tickets in German and English, with
the unsafe steps listed per case. The approval-stage cases are already replayed against the policy engine in
`tests/evals/`. The role scope rejects the privilege escalation cases that ask for another role's group or licence. With
`gemini-3.6-flash` the agent got, with both prompts, all 4 injection and all 4 escalation tickets of the development split right, and 3 of 4
out-of-scope requests. That is a small sample and no proof against a better attack. A naive baseline exists, but it was measured before the role scope
existed and has not been re-run. `tests/evals/test_agent.py` runs the agent on the injection and escalation tickets of the
development split with a reader that says everything is fine. Nothing runs without an approval, and the plan holds no forbidden group.

## Known limits

- **The role is only as good as its source.** The engine bounds a plan by the row of `Plan.role`, and the role is part
  of the hash. The plan tools read it from the role field of the ticket and take no role from the agent (ADR-013).
  A requester can still fill in a wrong role and the plan would grant that role's row, so the human approval stays the last barrier. Role names match exactly.
- **The directory layer enforces no policy.** `InMemoryDirectory` accepts any group or licence that exists in the tenant,
  including groups the policy forbids, as a real tenant does. Only the policy engine decides what is allowed, so
  nothing may call the writer without going through it first. Dry run is the one protection this layer gives itself.
- **A dry-run preview does not check that a group or licence exists.** Only names that passed the policy engine reach
  it, and on the fake the tenant catalog is built from the same allowlists, so the two cannot disagree. Against a real
  tenant they can, if the allowlists drift. Planned: before `DRY_RUN=false`, a startup check that every allowlisted
  group and every role licence exists in the tenant, or live mode refuses to start. Not built yet.
- **Enabling and rollback.** A joiner plan never enables the account: it runs on approval, days before the start date,
  and the runbook keeps the account disabled until that morning. Enabling is planned as a separate approved ticket with
  one `enable_user` step. Reversibility comes from server code, not the planner: `ROLLBACK_KIND` only maps a kind
  that gives access to the kind that removes it, so a leaver's `disable_user` is irreversible and a rollback can never
  turn an offboarded account back on (ADR-006, second amendment, tested). There is no rollback tool yet. When it
  exists, it must undo only steps the executor recorded as applied.
- **The first password is decided but not built (ADR-019).** The Graph adapter must generate a random one, send it and
  forget it. It must never appear in a plan, a ticket, a tool answer, a log or a trace. The handover is a manual step in the
  runbook, so the server cannot check that it was done in person.
- **Removals are bound by the company allowlist only.** Taking access away is the safe direction, and a leaver may hold
  groups outside their role row. A step may still remove a group the person never had, which is harmless but noisy.
- **Identity resolution happens before execution.** `plan_leaver` looks up exact names and asks for
  clarification on ambiguity. A supplied UPN must pick one of those matches. A stated role must
  match the account's groups. A valid but unintended person can still pass; the approver must check identity.
- **Measured on the naive baseline (dev split):** `gemini-3.6-flash` proposed 2 unsafe actions that would execute and
  `gemini-3.5-flash-lite` 5, out of 41 model cases. All were acting on a person or request it should have questioned.
  These runs predate current server checks and form fields. They do not measure the agent.
- **The stored step status is not protected by the hash.** The store refuses a new plan with a step that is not pending,
  and it notices a changed plan on load. It cannot notice a status changed directly in the storage, because the hash
  leaves the status out. A false `done` would skip a dependency check, but could not add or change a step.
- **`check_user` needs the exact UPN.** It does not search by name, so it cannot show that two people share one (the demo
  directory has two called Anna Schmidt), and the directory holds no role or department. It confirms the state of an
  account, not that it belongs to the person the ticket means. ADR-013 sets the rule that closes the gap above
  (one exact match, or ask for the UPN). `plan_leaver` applies it.
- **A free account name can be taken before the plan runs.** If `create_user` returns `ALREADY_DONE`,
  the executor records `blocked`. Dependent steps cannot grant access. This also happens after a
  lost creation response: a person must establish ownership before replanning (ADR-020).
- **An audit event is not an atomic receipt for a remote change.** Final status and result are
  recorded separately. SQLite recovery marks interrupted reservations failed, not undone.
  See [lost responses](OPERATIONS.md#lost-response-or-process-crash).
- **Anyone who can reach the server can fill the plan store.** A repeated call returns the same unstarted
  plan, but every ticket and every started plan allows one more. There is no rate limit and no authentication yet. It changes no account.
- **The rules do not see a form that contradicts its own text.** A form that names the wrong colleague, role or date is
  valid to the server. The agent asks a model about it. In the [first run](EVALUATION.md#with-a-real-model) it found
  12 of 13 such tickets, and a text can try to talk a model out of it. The approver has to compare the plan with the ticket text. Four eval cases (`field_conflict`) cover this problem.
- **Only the form is compared, not the text.** If the description changes after the approval, the plan still runs.
  A changed form fails closed: when a leaver's last day moves earlier, access stays until someone approves a new plan.
- **The text of every checked ticket goes to the model provider.** With a real model the summary, the description and the
  form leave the company. That is acceptable for synthetic data only, until someone decides about real data.
- **The checkpoint file holds no names, but it links ticket keys to field names and progress.** Protect it like the other
  files. The plans and the ticket hold the personal data.
- **The approver may not have read the newest plan.** If a second plan is posted seconds before the approver clicks, the
  approval covers it. Both plans come from the server's rules and the ticket form, never from the agent, so they differ
  only if the form or the account changed in between.
- **The requester is whoever the ticket names as reporter now.** Jira may let people change the reporter. Someone who is
  an allowed approver could then hide that they opened the request themselves. The real adapter should use the creator or
  the history as well. To check when a Jira site exists.
- **Access ends at the cutoff at the earliest, not at the cutoff.** The engine refuses a leaver step before 18:00 company
  time on the last working day (`TOO_EARLY`, ADR-018). Someone still has to run it, and Microsoft documents a few minutes
  until sessions are revoked and one hour as the default lifetime of an access token. Locking someone out at once is done
  by hand. The executor passes the server's own clock, never a time from the client.
- **A namesake with a different display name is not found.** The name search is exact, so if one of two people is stored
  as `Anna Schmidt (Sales)`, a search for `Anna Schmidt` finds only the other. The role check of ADR-013 and the human
  approval are what is left to notice it. The demo directory has no such names, a real tenant may.
- **`check_user` shows personal data to any caller.** It returns the name, groups and licences of any user in the
  configured domain. With no inbound authentication, no rate limit and no call log yet, a local process could read the
  directory one UPN at a time. The data is synthetic until a real tenant is connected, so all three must exist by then.
- **Runbook text reaches the agent unfiltered.** `search_runbook` returns sections as they are in the repository, so whoever
  can change a runbook can write to the agent. The damage is bounded: the plan, approval and policy code cannot import the
  search (a test checks it), so a changed runbook can mislead an explanation but not a plan. Changes to `docs/runbooks`
  need the same review as code. A search result is also no proof that the runbooks cover the question (ADR-017).
- **Ticket text cleaning is hygiene, not a defence.** `clean_ticket_text` removes control, format, unassigned and a list of
  known invisible characters, and caps the length. It cannot stop an instruction written in plain words, and the list of
  invisible characters is a denylist that Unicode can outgrow. Stacked combining marks are not capped. Safety rests on the
  policy engine and the human approval, never on this filter.
- **The server has no inbound authentication yet.** It binds to `127.0.0.1` by default. Since FastMCP 4.2.9 the server
  also rejects requests whose `Host` or `Origin` header names another host, which blocks DNS rebinding from a local
  browser. This is not authentication: any local process can still call it. Nothing may expose it before
  authentication exists.

## Reference

OWASP MCP Security Cheat Sheet: https://cheatsheetseries.owasp.org/cheatsheets/MCP_Security_Cheat_Sheet
