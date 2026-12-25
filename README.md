# kleber

A coding agent that runs on a laptop, with the checks to know whether its code is good. The model can be changed with one command, and the checks do not care who wrote the change: the local model, Claude, Codex, Gemini or a person.

It runs on a MacBook Air with 32 GB that is also the everyday computer. Paid models plan and review; the local one implements as much as it can.

## How it fits together

```mermaid
flowchart LR
  plan["Paid model<br/>writes the task"] --> work["Pi + local model<br/>implements"]
  work --> gate["kleber gate<br/>checks the change"]
  gate -- "what failed and how to fix it" --> work
  gate -- "evidence" --> review["Paid model<br/>reviews"]
  review -- "findings" --> work
  review --> merge["merged"]
  merge --> report["kleber report<br/>did it hold?"]
  report -. "where to improve" .-> plan
```

| Piece | What it does |
|---|---|
| **A model profile** ([`models/`](models/)) | One file per model: its name, server and limits. Any OpenAI-compatible server works |
| **[Pi](docs/adr/0005-coding-worker.md)** | The coding agent that uses the active model |
| **oMLX** | Serves the model on the Mac; only the Mac itself can connect |
| **`kleber gate`** | Checks one change before it is merged, with no model involved |
| **`kleber report`** | Shows how the merged changes turned out, for any GitHub repository |

## Quality

**Before the merge, `kleber gate`** runs the repository's own checks on one commit, then looks at what the change did: files outside the task, loosened checks, complexity, and new lines that no test runs. Each repository has a small profile; [Lagom's](gate/profiles/lagom.toml) is the first ([ADR 0007](docs/adr/0007-quality-gate.md), [results](docs/results/2026-12-24-gate-lagom.md)).

**After the merge, `kleber report`** answers what no check can: did the change hold? It traces each fix back to the pull request that introduced the defect. No profile needed ([ADR 0008](docs/adr/0008-coding-harness-only.md), [results](docs/results/2026-12-25-report-lagom.md)).

Lines of code are not counted, and there is no single score.

## How good is the local model?

Qwen4-35B-A3B solved 11 of 12 small bug fixes and 4 of 5 larger tasks; Sonnet alone solved the 5. **There is no saving in paid tokens yet**, because the reviews cost as much as Sonnet writing the code ([results](docs/results/2026-12-24-coding-tasks.md)). For now, small and well-defined tasks go to the local model.

## Everyday use

| Command | Effect |
|---|---|
| `kleber on` / `kleber off` | Load the model / stop and free the memory |
| `kleber model [name]` | List the models, or change the active one |
| `kleber-pi -p "<task>"` | Run a coding task in the current repo |
| `kleber gate` | Check the last commit of the repo in this folder |
| `kleber report` | Page on the quality of the repo's merged pull requests |

Nothing starts on login. To install: `make omlx-install omlx-service model-pull coding-install gate-install cli`. The full guide is [docs/operations.md](docs/operations.md), and the next steps are in [docs/plan.md](docs/plan.md).

## Isolation

Everything lives under one private directory, `~/.local-llm`, and `make nuke` removes all of it: no Homebrew, no global `pip`, no `npm -g`. Secrets stay there too, never in this repository.

## Decisions

| ADR | Decision |
|---|---|
| [0005](docs/adr/0005-coding-worker.md) | A paid model plans, Pi with the local model implements, a paid model reviews |
| [0006](docs/adr/0006-local-model-qwen4.md) | Qwen4-35B-A3B as the local model |
| [0007](docs/adr/0007-quality-gate.md) | One quality gate for any repository and any model |
| [0008](docs/adr/0008-coding-harness-only.md) | Coding harness only; models as profiles; a report on merged changes |

ADRs 0001 to 0004 describe the personal assistant this project started as.

## License

[Apache-2.0](LICENSE).
