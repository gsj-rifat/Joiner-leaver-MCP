# Decisions

Decision log. Newest at the bottom. Operational constraints discovered during development are recorded here too.
See [HOME.md](HOME.md) for the overview.

## ADR-001: Python with uv

- **Decision:** Python 3.12, managed with `uv` and a committed lockfile. Lint with ruff, type-check `core/` with mypy in strict mode, test with pytest.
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
- **Consequences:** The contract tests can run unchanged against the Rust engine. Audit events carry the full list of reasons. The Rust engine must reproduce the plan hash byte for byte, which is why the algorithm is specified in [ARCHITECTURE.md](ARCHITECTURE.md#plan-hash) and pinned by a golden test vector.

## Open decisions

- LLM provider for the planning step. Keep the client swappable.
- Hosted database for audit and checkpoints (start with SQLite locally).
- Licence of the repository.
- Jira plan and project type. Verify plan limits before relying on automation features.
- Entra: confirm that the tenant allows user creation, disabling, direct licence assignment and session revocation through Graph.

## Operational constraints learned

None yet.
