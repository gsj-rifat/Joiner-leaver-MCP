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

## Open decisions

- LLM provider for the planning step. Keep the client swappable.
- Hosted database for audit and checkpoints (start with SQLite locally).
- Licence of the repository.
- Jira plan and project type. Verify plan limits before relying on automation features.
- Entra: confirm that the tenant allows user creation, disabling, direct licence assignment and session revocation through Graph.

## Operational constraints learned

None yet.
