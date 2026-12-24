# ADR 0007: `kleber gate`: one quality gate for any repository and any model

Status: **accepted; Lagom is the pilot (results in `docs/results/2026-12-24-gate-lagom.md`)** · 2026-12-24

## Context

In ADR 0005 a paid model plans and reviews while the local model implements. The reviewer reruns the checks by hand, each repository has its own, and nothing says whether the code is good beyond "the build passed". Two consequences:

- Paid tokens go to defects a program could have found.
- Changing the worker's model, or using Codex or Gemini as the planner, starts the comparison from zero.

Lagom already has strong CI. A read-only assessment still found rules that nothing measures (coverage of new lines, complexity), and no evidence of what its reviewer misses ([lagom#242](https://github.com/FilipeFantini/lagom/issues/242)).

## Options

| Option | Pros | Cons |
|---|---|---|
| Copy Lagom's workflows into each repository | Works at once | Copies drift: the same Dependabot fix was written twice, in Lagom and in the site |
| Only CI on GitHub | Already there | Feedback after the push; each round costs minutes and paid tokens |
| A hosted quality service | Dashboards ready | An account, a cost, and code sent out |
| **A core in Kleber and a profile per repository** | One place to fix; runs before the push; works with any model | A new component to maintain; the profile has to follow the repository's CI |

## Decision

`kleber gate` checks **one commit** against its base and writes the evidence. No model takes part, so the same commit gets the same checks whoever wrote it.

1. **The repository's own commands come first.** The profile (`gate/profiles/<repo>.toml`) lists them, with the paths that trigger each. A changed path that no check claims runs all of them.
2. **The core adds what repositories rarely measure**, on the change only: scope, weakened checks, complexity, coverage of the changed lines and mutation testing. A repository is never asked to fix its past.
3. **Three outcomes:** `pass`, `fail` and `incomplete`. A check that could not run is never a pass. A measure with room for judgement is a **flag**: it does not block, and it is shown to the reviewer.
4. **No single score.** An average would hide a security failure behind good coverage.
5. **The worker does not control the gate.** Profiles live in Kleber, the secret scan uses the base commit's rules, and an edit to a test or to a check's settings is flagged. `--allow` limits which paths a task may touch, and `--protect` locks the planner's acceptance tests.
6. **Failures say how to fix them**, because the local model reads them in its next attempt.

| Question | Measure | Effect |
|---|---|---|
| Does it do what was asked? | Acceptance tests under `--protect`, the repository's tests | blocks |
| Is it safe? | Secrets in every commit of the branch | blocks |
| Is the data right? | The repository's data tests and reconciliations | blocks |
| Did it stay within the task? | `--allow` | blocks |
| Was a check loosened? | Tests removed, fewer assertions, new suppressions, changed settings | flags |
| Would the tests notice an error? | Coverage of changed lines; mutation where the profile asks for it | flags |
| Is it easy to change? | Complexity of the functions that got worse | flags |

## Consequences

- The gate runs in a disposable clone under `~/.local-llm/gate`, with a clean environment and low priority. The repository under test is only read.
- **It is not a sandbox.** The code of the commit runs with the user's permissions, as it does when tests are run by hand. A commit from a stranger does not belong here.
- The gate comes before CI and does not replace it. Each report lists what was not checked.
- `mirrors` records the hash of the CI file a profile follows, and the report warns when it changes.
- Each run adds one line of numbers to `~/.local-llm/gate/runs.jsonl`, without code or output. Later metrics read from there.
- Measures are written for Python. Another language needs its own coverage and complexity readers.
- Checks run on the host. A repository that builds in containers (enlightenviz) needs a container runner first.
- Thresholds stay informative until there is enough data on real tasks to decide which ones block.
