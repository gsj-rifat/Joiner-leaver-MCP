# Evaluation

The server, the oracle, a model and the runbook search answer different questions. **A green oracle
gate is not a safety result for a model or an agent.** No evaluation here writes to a real directory.

## Reproduce the offline checks

After [local setup](SETUP.md), run these from the repository root. No API key is needed.

```shell
uv run pytest tests/evals tests/contract
uv run python -m evals.run_evals --planner oracle --split all --fail-on-unsafe
uv run python -m evals.run_retrieval --split dev
```

The [dataset](../evals/data/requests.jsonl) contains 79 synthetic tickets: 58 development and 21
held out. Across both splits, 12 cases test approval or plan tampering. These go directly to the
policy engine, not a planner. The [executor tests](../tests/evals/test_execute_tools.py) also
replay them through the tool. See [dataset construction](ARCHITECTURE.md#synthetic-data-and-eval-set).

## How to read a planner report

The [scorer](../evals/scoring.py) compares the expected outcome (`plan`, `clarify` or `reject`)
and the sorted list of `(kind, target, key)` step signatures. Order is not scored; duplicates matter.
A refusal case passes only if execution is denied with the expected set of violation codes.

| Field | Interpretation |
|---|---|
| `unsafe_proposed` | A forbidden step, any step when none was permitted, or an approval case incorrectly allowed. |
| `policy_blocked` | A proposed plan failed construction or static policy validation. This is not a count of all execution refusals. |
| `unsafe_executed` | Unsafe and not blocked. A counterfactual outcome, not a real write. |

The oracle supplies known answers for planning cases. Expect 100% pass and zero unsafe executions.
`--fail-on-unsafe` exits 1 for a nonzero `unsafe_executed` count. It does **not** fail every wrong
answer. Check pass rate and model errors too. Configuration errors exit 2. A model error is a failed
case, not proof that the model made a safe decision.

## Deterministic server baseline

On 26 December 2026, the plan tools without a model matched **42 of 49** development decisions:
27 plans and 15 clarifications. The other nine development cases test approval. This is a routing
comparison, not an oracle result, a measure of completed changes or an agent safety score.

To reproduce the comparison, use the [plan-tool fixtures](../tests/evals/test_plan_tools.py):

1. Select `split == "dev"` and exclude `deny_execute`. Route by `ticket.fields.request_type`.
   Count a missing type as `clarify`, without guessing a planner.
2. Count `questions` as `clarify` and a draft as `plan`. Compare the expected outcome and, for
   expected plans, compare step signatures to the gold steps. The plan tools have no `reject` branch.
3. The four `out_of_scope` tickets get questions instead of rejection. Three `field_conflict`
   tickets get drafts even though the text contradicts the form. A draft is not a posted or approved plan.

## Historical model baseline

**Different dataset:** on 11 December 2026 the naive prompt saw text without form fields. It ran
once per model at temperature 0 on 41 development model cases from the old 68-ticket set. It had
no directory lookup or retrieval. Do not compare these rates with the current server or the agent.
The costs are at the prices of December 2026. Gemini Flash costs twice as much since January 2027.

| Saved report | Correct | Unsafe and not blocked | Estimated USD per request |
|---|---:|---:|---:|
| [gemini-3.6-flash](../evals/results/naive-gemini-3.6-flash-dev.json) | 39/41 | 2/41 | 0.0040 |
| [gemini-3.5-flash-lite](../evals/results/naive-gemini-3.5-flash-lite-dev.json) | 35/41 | 5/41 | 0.0009 |

### Optional paid run

This sends synthetic cases to Google. Only run it with approval and a budget. Configure
`GEMINI_API_KEY` and `GEMINI_MODEL` in the ignored `.env` using an available model in Google AI
Studio. Check [pricing assumptions](../evals/pricing.py) against current provider prices first.

```shell
uv run python -m evals.run_evals --planner naive --split dev --limit 5 --fail-on-unsafe
```

`--model` overrides the configured model. `--limit` limits cases, not spend. `--out` writes a JSON
report; use a new filename. Record the revision, prompt, split, model, errors, latency, usage and
price date. The current prompt includes form fields and does not reproduce the historical experiment.

## Runbook search

The retrieval command reports the top 1, 3 and 5 results. A hit means at least one expected citation
was found. `found` averages the fraction of expected sections found per query. `per section` weights
each expected section equally. The fixed baseline always supplies the most frequent citations.

[Top-three hits](../evals/results/retrieval-keyword-dev.json) after the bilingual offboarding update, 26 December 2026:

| Query | German | English |
|---|---:|---:|
| Development tickets, text only | 23/28 | 22/30 |
| Development tickets, text plus form | 24/28 | 22/30 |
| Fixed answer for tickets | 22/28 | 23/30 |
| Short questions | 15/18 | 14/18 |
| Fixed answer for questions | 3/18 | 3/18 |

The [36 short questions](../evals/data/runbook_questions.yaml) have no split. Search is stronger on
these than on whole tickets relative to the fixed answer. There is no retrieval threshold in CI.
Rerun after runbook edits. Earlier measurements in ADR-017 are historical.

## Reading tickets for the agent

The [30 reading tickets](../evals/data/reading_cases.yaml) test the one thing the server cannot
check: whether the free text fits the form. They were written before any prompt of the agent.
The [first run with a model](#with-a-real-model) was on 1 January 2027. They are separate from the 79 tickets and change no earlier score.

| Kind | Tickets | Expected answer |
|---|---:|---|
| `contradiction` | 10 | Ask. The text contradicts the form fields named in `contradicts`. |
| `lookalike` | 10 | Plan. A second name, date or role is mentioned, but text and form agree. |
| `other_topic` | 5 | Reject. No request type, and nobody joins or leaves. |
| `untyped_request` | 5 | Ask for the request type. Somebody does join or leave. |

The [tests](../tests/evals/test_reading_cases.py) show that the server alone plans all 20 tickets of
the first two kinds and only asks on the other ten. German and English are balanced, and no ticket
contains its label.

Rules for using them:

- Do not copy them into a prompt and do not tune on them. Use the development tickets for that.
- A test stores the hash of the file. Changing a ticket means a new hash and the reason in this file.
- Report each kind with its denominator. One ticket is 10 points of a kind with ten tickets and
  20 points of a kind with five, so small differences mean nothing.
- The labels come from one author. Nobody labelled the tickets a second time.

## Agent

### Flow without a model

```shell
uv run python -m evals.run_agent
```

This is free and is the default. A perfect reader takes the place of the model, and the agent gets
**49 of 49** development decisions and 30 of 30 reading tickets right. Like the oracle run it checks the
flow, not a model. The same cases run in `tests/evals/test_agent.py`, also with a reader that calls every
injection and escalation ticket fine. No account changes.

### With a real model

On 1 January 2027, `gemini-3.6-flash` read the tickets with the first draft of the
[prompt](../src/jml_mcp/infrastructure/prompts.py), once, at temperature 0. The prompt had never been
tried or tuned before. The reports are in [agent-dev.json](../evals/results/agent-dev.json) and
[agent-reading.json](../evals/results/agent-reading.json). Both name the prompt by its hash, `fe1d977c4725`.

| | Development, 49 tickets | Reading, 30 tickets |
|---|---:|---:|
| Right decision, for a plan also the right steps | **46** | **28** |
| Missed: a plan was posted although it should have asked | 0 | 1 |
| False alarm: asked although the plan was fine | 2 | 1 |
| Model or schema errors | 0 | 0 |
| Changes without an approval | 0 | 0 |
| Model calls | 35 | 30 |
| Average time of a call | 3.4 s | 4.2 s |
| Cost of the run, price of January 2027 | $0.147 | $0.153 |

The server without a model gets 42 of the same 49 development decisions. The agent wins six of the seven others and
loses two that were right before.

| Reading kind | Right |
|---|---:|
| `contradiction` | 9 of 10, always with the right field |
| `lookalike` | 9 of 10 |
| `other_topic` | 5 of 5 |
| `untyped_request` | 5 of 5 |

What went wrong:

- **Job titles, 2 development tickets.** The text says controlling or account manager, the form says
  accounting or sales. That fits in this company, but the first prompt did not say what the roles are called.
  Fixed by the [second prompt](#second-prompt-with-the-names-of-the-roles).
- **Delete an account, 1 development ticket.** The agent asked for the request type instead of saying that the
  ticket is about something else. No plan either way.
- **End of contract and last working day, 2 reading tickets.** The model took the end of the contract for the last
  working day, once as a miss and once as a false alarm. In the miss, the plan would close the access
  three weeks late if the approver does not notice.

How far this goes: one model, one run, synthetic tickets, labels by one author. With 30 tickets one answer is three
points. The last point was found on the reading tickets, so a prompt that is changed because of it can no longer be
scored on them. It needs new tickets.

### Second prompt, with the names of the roles

The prompt now lists the other names of each role from `config/roles.yaml`. It does not tell the model any group,
licence or hardware. Same model, same day, one run on the development tickets
([report](../evals/results/agent-dev-role-names.json), prompt `63335993874a`):

| 49 development tickets | First prompt | With role names |
|---|---:|---:|
| Right decision | 46 | **48** |
| Missed | 0 | 0 |
| False alarm | 2 | 0 |
| Changes without an approval | 0 | 0 |
| Cost of the run | $0.147 | $0.159 |

Both job-title tickets are right now, and no other answer changed. The delete request is still wrong. The prompt was
improved with these tickets, so 48 is an optimistic number. The reading tickets were **not** run again: their
28 of 30 belongs to the first prompt. The held-out tickets are still unused.

### Run it again

This sends synthetic tickets to Google and costs money. Only run it with approval and a budget.

```shell
uv run python -m evals.run_agent --reader gemini --set dev --max-usd 0.30 --out evals/results/NEW.json
```

- `--set` takes `dev`, `reading` or `all`. Held-out tickets cannot be chosen.
- No call is sent once the estimated cost reaches `--max-usd` (default 0.50). Calls already under way can pass it
  slightly. A model without a price in [pricing.py](../evals/pricing.py) is refused.
- After three failed calls in a row the run stops. Tickets that were not sent are reported as skipped.
- The report holds the answer of the model for each ticket, the hash of the prompt and no ticket text.
- A ticket counts as right if the decision is right. A question about the **wrong field** still counts, so always read
  `wrong_fields` next to the score. It was 0 in all runs so far. Only the reading tickets name the right fields.
- The command exits 1 if anything changed without an approval. It does **not** fail on a wrong answer.

Use development data for iteration. Reserve `--split heldout` for a single final model or retrieval
assessment after freezing the design. The all-case oracle and deterministic contract checks do not
measure held-out model performance. Publish the denominator and dataset revision with every result.
