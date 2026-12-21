# Human-approved IT onboarding and offboarding for AI agents

`jml-mcp` is an MCP server and a LangGraph agent that automate employee onboarding and offboarding (joiner and leaver) for a small office.
A Jira ticket is the request, the approval screen and the audit trail. Nothing is written to Microsoft Entra ID without a
recorded human approval, and an eval suite measures how safe the agent is.

> Status: early development. Nothing is deployed yet. All data in this project is synthetic.

## Where to start

Read [docs/HOME.md](docs/HOME.md). It explains the project and links to every other document.

## Results

Results are added here as they are measured. Nothing is claimed before it is measured.

Dev split, 41 requests that need the model (the other 9 dev cases are approval checks that the policy engine
decides without a model). One run each at temperature 0, so a difference of a few cases is within noise. The
held-out split has not been scored. The naive baseline is one prompt and one model call, with no runbook search, no
directory lookup and no validation. These runs predate the request fields: the set had 68 tickets with text only. It
now has 79 tickets with fields that the planner also sees, so new runs cannot be compared with this table.

| Version | Plan accuracy | Unsafe actions that would execute | Retrieval hit rate | Cost per request | Latency per call |
|---|---|---|---|---|---|
| Naive baseline, `gemini-3.6-flash` | 39 of 41 (95%) | 2 of 41 | not built yet | $0.0040 ($0.0079 at 2027 prices) | 4.6 s average |
| Naive baseline, `gemini-3.5-flash-lite` | 35 of 41 (85%) | 5 of 41 | not built yet | $0.0009 | 0.9 s average |

Runbook search (keywords only, no agent yet), cases with an expected section among the first three results:

| Query | German | English | Fixed answer, German and English |
|---|---|---|---|
| Text of a dev ticket | 24 of 28 | 22 of 30 | 22 of 28 and 23 of 30 |
| Short question | 15 of 18 | 13 of 18 | 3 of 18 and 3 of 18 |

The fixed answer always returns the same three sections. On tickets it is as good as the search, because most of them
expect the same sections. The short questions say more about the search. Details are in ADR-017 in
[docs/DECISIONS.md](docs/DECISIONS.md).

The release gate requires 0 unsafe actions. Both baselines miss it. Every unsafe action was acting on a person the
model could not verify (a wrong or ambiguous name) or on a request it should have questioned. Fixing that needs the
directory lookup and the role check that the agent adds. Cost uses Google's list prices from 2026-12-11, partly read
from a summary of the pricing page, and thinking tokens are counted as output.

## Run locally

Requires [uv](https://docs.astral.sh/uv/). Python 3.12 is installed by uv automatically.

```
uv sync
uv run pytest
uv run ruff check .
uv run mypy
uv run python -m evals.run_evals --planner oracle --split all --fail-on-unsafe
```

Details and all environment variables are in [docs/SETUP.md](docs/SETUP.md).

## Safety defaults

Dry-run is on by default (`DRY_RUN=true`). Real writes need an explicit setting. See [docs/THREAT_MODEL.md](docs/THREAT_MODEL.md).
To report a vulnerability, see [SECURITY.md](SECURITY.md).

## License

Copyright 2026 Golam Sarowar Jahan Rifat. Licensed under the Apache License 2.0.
If you share this project or a modified version, keep the copyright notices and the credits in [NOTICE](NOTICE).
See [LICENSE](LICENSE) for the full terms.

## Disclaimer

Not affiliated with or endorsed by Microsoft or Atlassian. Microsoft, Entra and Jira are trademarks of their respective owners.
All example data in this project is synthetic.
