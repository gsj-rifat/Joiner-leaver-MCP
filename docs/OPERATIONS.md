# Operating the local server

**Scope: one local process, synthetic tickets and a simulated directory.** The server is not a hosted
identity service. Keep `MCP_HOST=127.0.0.1` and `DRY_RUN=true`. There is no inbound authentication,
rate limiting, scheduler or real tenant connection. See [setup](SETUP.md) and the [tool reference](MCP_REFERENCE.md).

## Start and verify

1. Start from the repository root. For persistence set `DATABASE_PATH` to an absolute path ending
   in `.db` in an existing, private local folder outside the checkout. Do not use a network share.
   Confirm the intended file before a restart: a missing file creates an empty database.
2. Run `uv run python -m jml_mcp`. Connect to `http://127.0.0.1:8000/mcp` with an MCP client.
3. Check `tools/list` against the reference. `get_request` with `{"issue_key":"HR-101"}` should
   return a joiner form. This checks the demo backend, not a connection to Jira or Entra.
4. To verify persistence, run `plan_joiner` for `HR-101`, record its `plan.plan_id`, stop the
   server with Ctrl+C and wait for the process to exit. Restart with the same configuration.
   `get_audit` for that ID should show seven pending steps in SQLite mode.

## What survives a restart

| State | Without `DATABASE_PATH` | With `DATABASE_PATH` |
|---|---|---|
| Plans, step statuses, execution audit | Lost | Retained in one file |
| Ticket comments, approval history, sub-tasks | Lost | Lost |
| Changes to the simulated directory | Reset to seed data | Reset to seed data |
| Agent checkpoint | Retained in the file the agent was opened with | Retained in the file the agent was opened with |

The file is a record of the previous execution, not proof of current directory state. On the fakes,
a saved plan can be read after restart but its approval has gone. No MCP tool can restore or grant it.
The [restart tests](../tests/adapters/test_sqlite_restart.py) also model a ticket system and directory
that live outside the process. That is different from restarting the standalone demo.

## Investigate a partial plan

Start with the original `plan_id`, not a new plan. Call `get_audit` and match the `step_id` to its
events in append order. Read `check_approval` again. If approval has gone, stop. Never use an old
approval response to resume execution. The server checks each step again.

| Step status | What to do |
|---|---|
| `pending` | Check approval, `depends_on` and `not_before` in the audit answer. A refusal need not change status. |
| `running` | Wait and read the audit again. A disconnected caller does not cancel execution. Do not start another copy. |
| `failed` | Inspect the error and establish whether the change landed. Retry the same step only after resolving the cause. |
| `blocked` | Stop. A person must verify the account and plan again. Never give an existing account the new user's access. |
| `simulated` | Report a preview only. It satisfies dependencies only in dry run. Check `mode` in the audit answer. |
| `done` | Do not repeat the change. Inspect the result to distinguish `applied` from `already_done`. |

`rolled_back` is reserved in the model. There is no rollback tool. A failed step need not hold up
independent steps. A dependent step must wait. For `TOO_EARLY`, use `not_before` from `get_audit` and
the [timing rules](ARCHITECTURE.md#timing). The ticket must stay approved through the last step.
The server does not wake itself at the cutoff or after the licence hold.

### The request form changed after the approval

Every step is refused with `FORM_CHANGED`, also in the middle of a plan. Nothing already done is undone.

1. Compare the form with the posted plan. If the change was a mistake, restore the form. The approval counts again.
2. Otherwise a person moves the ticket back from Approved. Plan again, post the new plan and get a new approval.
3. **If a leaver's last day moved earlier, act at once.** Access stays until the new plan is approved and run.
4. If a joiner's account was already created, planning asks about the existing account. A person has to settle it.

Only form fields are compared. A changed description or comment does not stop a plan.

### Lost response or process crash

- An `allowed` event precedes a change. It is not proof of completion. The final status and the
  final event are separate writes. If they disagree or the tool says the change could not be
  recorded, stop and have a person reconcile the target and audit. Do not edit the database.
- On opening the SQLite file, the server changes leftover `running` steps to `failed` and appends
  `INTERRUPTED` in the same transaction. It does **not** rerun them. The file lock excludes another
  local worker, but cannot establish what a remote service did before the response was lost.
- Repeating a planning or posting call after a lost answer is safe. It returns the same plan until a step has
  started, and adds no second comment for the newest plan.
- A repeated group addition can return `already_done`. Account creation that finds an existing
  account blocks the plan, even if the earlier attempt created it. Session revocation can run again.
  Do not treat an idempotency key in the log as an exactly-once guarantee.

### The agent stopped or crashed

Run the agent for the same ticket again. It goes on where it stopped, and a repeated call changes nothing
twice. Do not edit the checkpoint file.

| The run ends with | What to do |
|---|---|
| `waiting` for `approval` | A person decides on the ticket. Then run again. |
| `waiting` for `time` | Run again at `until` or later. Nothing does this by itself yet. |
| `waiting` for `person` | Read the newest comment of the server on the ticket. If there is none, the ticket was approved before its plan was posted: move it out of Approved and run again. |
| `asked` or `other_topic` | The requester corrects the ticket. Then run again. |
| `MODEL_FAILED`, `MODEL_ANSWER_INVALID` | Nothing was posted. Run again later. If it stays, plan by hand with the tools. |
| `SERVER_DOWN`, `SERVER_REFUSED` | Check the server and the ticket key, then run again. |
| `TICKET_KEEPS_CHANGING` | The form changed several times during one run. Run again when it is settled. |
| `UNEXPECTED` with the class of an error | A fault in the agent. Keep the checkpoint file and report it. |

A lost checkpoint file costs no safety. If no step has started, a new run finds the same plan. If one has,
the ticket needs a person, because a new plan cannot be posted on an approved ticket.

## Back up and restore SQLite

1. Stop new calls, wait for active work to finish and stop the process. Keep the original files
   together. Never remove a journal or try to break a lock to get a copy.
2. Copy the database and any matching `-journal` file together to private storage. Record the
   application revision and backup time. Plans contain names and account identifiers.
3. Restore the pair under their original filenames in a **separate** private folder. Set
   `DATABASE_PATH` to the restored copy. Use the matching application version and dry run.
4. Start one server. Check a known plan ID and its last recorded event with `get_audit`. Opening
   can perform crash recovery, so keep the untouched backup. A restore can predate changes already
   made elsewhere. Reconcile before any further execution.

If the version, schema, page check or a stored plan fails validation, preserve the files and error,
stop using the affected data and verify a known-good copy. Do not initialise a replacement over it.
See [common errors](SETUP.md#common-errors). There is no automatic migration or retention job.

## Before any hosted deployment

These are release requirements, not instructions for an existing environment. There is no deployment
target, monitoring service, on-call rotation or tested hosted recovery procedure in this repository.

| Area | Evidence required before rollout |
|---|---|
| Deployment | Document the target, revision, config, secret references, migration and rollback procedure. Test authenticated access, least privilege, rate limits and a dry-run smoke test in an isolated test tenant. |
| Live writes | Refuse volatile storage, validate tenant groups and licences, and test approval withdrawal and uncertain provider responses. Do not share this SQLite file across replicas. |
| Monitoring | Assign an owner and test alerts for overdue leaver steps, stuck reservations, audit write failures, storage capacity and provider errors. Exclude ticket text, credentials and personal fields. |
| Incident response | Name the responder, escalation route and authority to pause writes. Practise isolating the service, preserving evidence, reconciling external state and authorising recovery. |
| Retention | Approve data locations, access, deletion periods and backup expiry for plans, logs and future checkpoints before using real data. |
| Disaster recovery | Set acceptable data loss and downtime, then time a restore drill. Reconcile outstanding changes and approvals before resuming. Record results and sign-off. |

For a suspected unintended change, stop new execution, preserve the plan ID, step ID, event times and
revision, and request human review. Never publish raw plans or database files. Report security problems
through [SECURITY.md](../SECURITY.md).
