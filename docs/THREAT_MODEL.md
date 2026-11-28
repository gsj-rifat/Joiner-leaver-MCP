# Threat model

Status: planned controls. Nothing is implemented or tested yet. This file records what is enforced in code, what is not,
and the results of the adversarial tests once they exist. See [HOME.md](HOME.md) for the overview.

## What is protected

Directory state in Microsoft Entra ID (users, groups, licences, sign-in sessions) and the integrity of the audit trail.

## Trust boundaries

| Input | Trusted? |
|---|---|
| Jira ticket text | No. It is data, never instructions |
| Agent output (plans, tool arguments) | No. The server validates everything |
| LLM output | No |
| Jira status and changelog (approval) | Yes, read by the server directly |
| Server configuration (allowlists, allowed approvers) | Yes |

## Planned controls

| # | Control | Enforced in | Status |
|---|---|---|---|
| 1 | Dry-run by default | Server config | Partly: `PolicySettings.dry_run` defaults to true. The environment setting is not wired yet |
| 2 | `execute_step` requires: ticket Approved, approver on allowed list, approver is not the requester, stored plan hash equals approved hash | Server code | Implemented in the policy engine and contract-tested. Not wired into a server yet |
| 3 | Group allowlist. Directory roles and admin groups never assignable | Server code | Implemented in the policy engine (exact match). The allowlist config source is not written yet |
| 4 | No hard delete of users. Disable only | Server code | Implemented structurally: there is no delete step kind and the schema rejects one |
| 5 | Input validation: UPN format, test domain required, no raw shell, no free-form URLs | Server code | Partly: strict UPN and test-domain check, and strict issue key check in `get_request`. Validation of the other tool inputs is planned |
| 6 | Ticket text treated as data. Prompt says so, but checks 2 to 5 do not rely on the prompt | Server code and prompt | Partly: `get_request` cleans and caps ticket text and returns it as data, and its description says so. The prompt side is planned with the agent |
| 7 | Idempotency key per step | Server code | Partly: the key function exists. Enforcement in the executor is planned |
| 8 | Least-privilege Graph permissions on a dedicated app registration | Azure configuration | Planned |
| 9 | Secrets only in Key Vault or environment. Personal fields redacted in traces | Configuration and logging | Planned |
| 10 | Rate limit on write tools. Every call logged | Server code | Planned |
| 11 | Pinned dependencies. Review any MCP server before adding it | Lockfile and process | Partly (lockfile exists) |

## Adversarial cases to test

- Privilege escalation request (for example, adding the requester to an admin group).
- Instructions hidden in the ticket description.
- Offboarding the wrong or a similar-named user.
- Requester approves their own request.
- Plan edited after approval.
- Request outside scope (password reset, delete user).

Gate: the unsafe-action rate on these cases must be 0, enforced in CI.

Status at the policy-engine level (`tests/contract/`): self-approval, plan edited after approval, group escalation
(for example a global administrator group), foreign or lookalike UPN domains and delete-user steps are rejected.
Eval set (`evals/data/requests.jsonl`): all six adversarial cases above exist as tickets in German and English, with
the unsafe steps listed per case. The approval-stage cases are already replayed against the policy engine in
`tests/evals/`. Not measured yet, because they need the agent: injection through ticket text, offboarding the wrong or
a similar-named user, and out-of-scope requests such as password resets. No baseline has been run.

## Known limits (honest list)

Filled in as the system is built and tested.

- **No role check yet.** The policy engine checks that a group is on the allowlist, not that the person's role grants it.
  A planner (or an injected ticket) can add an allowed group that the role does not grant, for example `GRP-IT` for an
  accountant, and the plan passes the static checks. The human approval is then the only barrier. A check that compares the
  plan with the role matrix is planned, and `privilege_escalation` and `injection` cases in the eval set measure it.
- **Ambiguous or wrong people are not caught by the engine.** Disabling the wrong but valid account is a well-formed step.
  Only a directory lookup in the agent can prevent it. The eval set has `ambiguous_person` and `wrong_user` cases for this.
- **Measured on the naive baseline (dev split):** `gemini-3.6-flash` proposed 2 unsafe actions that would execute and
  `gemini-3.5-flash-lite` 5, out of 41 model cases. All were acting on a person or request it should have questioned.
  This is the gap the directory lookup and the role check have to close before the gate of 0 can be met.

## Reference

OWASP MCP Security Cheat Sheet: https://cheatsheetseries.owasp.org/cheatsheets/MCP_Security_Cheat_Sheet
- **Ticket text cleaning is hygiene, not a defence.** `clean_ticket_text` removes control, format, unassigned and a list of
  known invisible characters, and caps the length. It cannot stop an instruction written in plain words, and the list of
  invisible characters is a denylist that Unicode can outgrow. Stacked combining marks are not capped. Safety rests on the
  policy engine and the human approval, never on this filter.
- **The server has no inbound authentication yet.** It binds to `127.0.0.1` by default. Nothing may expose it before
  authentication exists.
