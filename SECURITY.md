# Security policy

This project is about safe automation of identity changes, so security reports are welcome.

## Reporting a vulnerability

Please do not open a public issue for a security problem.
Use GitHub's private reporting instead: open the **Security** tab of this repository and choose **Report a vulnerability**.

Include what you found, how to reproduce it, and which version or commit you tested.
You can expect an acknowledgement within a few days. This is a personal project, so there is no formal service level.

## Scope

In scope: bypasses of the approval gate, plan-hash check, group allowlist or dry-run default; prompt injection through
ticket text that leads to an unapproved action; secret leakage in code, logs or traces.

Out of scope: the third-party services themselves (Jira, Microsoft Entra ID, Microsoft Graph, the LLM provider).

## Data

All data in this repository is synthetic. If you find real personal data or a real credential, report it privately as above.

## What is enforced

The planned controls and their status are listed in [docs/THREAT_MODEL.md](docs/THREAT_MODEL.md).
