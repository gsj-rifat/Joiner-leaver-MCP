# jml-mcp: Home

Single starting point for the project. Read this page first, then follow the links.

## What it is

`jml-mcp` automates employee onboarding (joiner) and offboarding (leaver) for a small office.

- A **Jira ticket** is the request, the approval screen and the audit trail.
- An **agent** (LangGraph) reads the ticket, builds a plan, and pauses for a human approval.
- An **MCP server** (FastMCP, Streamable HTTP) exposes a small set of tools. It is the only component that writes to
  Microsoft Entra ID, through Microsoft Graph, and it enforces the safety rules in code.
- An **eval suite** measures plan quality and safety. The unsafe-action rate must be 0.

All data is synthetic. The company and people are invented.

## Scope

In scope:
- Joiner: ticket, plan, approval, execution (create a disabled account, set usage location, add groups, assign licence,
  create a hardware sub-task), verification, closing comment.
- Leaver: disable account, revoke sessions, remove groups, remove licences after a hold period, create follow-up sub-tasks.
- Rollback for reversible steps. Server code decides which steps are reversible from the step kind, and a rollback
  only takes access away.
- Runbook search with citations (file and section), by keyword first (ADR-017).
- Approval bound to a hash of the plan. Audit log (Jira comments plus a database table).
- Eval suite, adversarial tests, CI gate, tracing, deployment on Azure.

Out of scope: password resets, general ticket triage, a large knowledge base, a UI beyond Jira, multi-tenant use.

Stretch goals: mover (role change), Jira webhook instead of polling, managed identity instead of a client secret,
local model mode, Azure AI Search, and a Rust implementation of the policy engine.

## How it works in one picture

```
Jira ticket (request, approval, audit)
        |
LangGraph agent (plan, pause for approval, resume, verify)
        |   MCP over Streamable HTTP
jml-mcp server (FastMCP): read, plan and write tools, policy checks in code
        |
Microsoft Graph (test tenant, least-privilege app registration)
```

Request lifecycle: `Requested -> Planned -> Pending approval -> Approved -> Executing -> Done | Failed | Rolled back`.

## Safety in short

- Dry-run is the default.
- A write step runs only if the ticket is Approved, the approver is allowed and is not the requester, and the stored plan
  hash equals the approved hash.
- Groups come from an allowlist. Admin roles are never assignable. Users are never hard-deleted.
- Ticket text is treated as data, never as instructions. The server does not trust the agent.

Full list and status: [THREAT_MODEL.md](THREAT_MODEL.md).

## Status

See [ACTIVITY_LOG.md](ACTIVITY_LOG.md) for what is done and the next step.

## Documents

| Document | What it covers |
|---|---|
| [ARCHITECTURE.md](ARCHITECTURE.md) | Layers, modules, data flow, request lifecycle, tool surface |
| [SETUP.md](SETUP.md) | Prerequisites, local setup, environment variables, external services |
| [DECISIONS.md](DECISIONS.md) | Decision log (ADRs) and operational constraints learned |
| [ACTIVITY_LOG.md](ACTIVITY_LOG.md) | Milestones, work in progress, next step |
| [THREAT_MODEL.md](THREAT_MODEL.md) | What is enforced in code, what is not, adversarial cases |
| [../README.md](../README.md) | Public front page and results table |
