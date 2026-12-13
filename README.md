# kleber

A personal assistant that runs on a laptop. It answers on Telegram, remembers preferences, reads files and images, sets reminders and, since Phase C, also writes code for other repositories. The model runs on a MacBook Air with 32 GB that is also the everyday computer, so most decisions here come from that constraint.

The point is not to avoid the cloud at any cost, but to see how far a local model can go before the cloud is actually needed. In other words, success is the share of requests answered locally ([ADR 0003](docs/adr/0003-routing-privacy.md)).

## How it fits together

```mermaid
flowchart TB
  phone["iPhone · Telegram"] --> tg["Telegram servers<br/>(hold messages while the Mac is off)"]

  subgraph mac["MacBook Air · 32 GB"]
    subgraph docker["Docker container"]
      hermes["Hermes Agent<br/>memory · skills · cron · tools"]
    end
    inbox[("inbox folder<br/>read-only")]
    t3["T3 Code<br/>Opus plans · Sonnet reviews"] --> pi["Pi<br/>coding worker"]
    omlx["oMLX (loopback only)<br/>Qwen4-35B-A3B"]
  end

  hermes -- "long-polling, outbound only" --> tg
  inbox -.-> hermes
  hermes --> omlx
  pi --> omlx
```

| Piece | What it does | Why it runs there |
|---|---|---|
| **Hermes Agent** | Memory, skills, scheduled jobs, tools and the Telegram gateway | In Docker, so its tools only see what is mounted into the container (a real permission boundary, not just an instruction in the prompt) |
| **oMLX** | Serves the model through an OpenAI-compatible API | Native, because the model needs Metal and unified memory; it only accepts connections from the Mac itself |
| **Qwen4-35B-A3B** | The model, shared by Hermes and the coding worker | Replaced Gemma 4 after the coding bake-off ([ADR 0006](docs/adr/0006-local-model-qwen4.md)) |

Telegram uses long-polling: the agent asks Telegram for new messages instead of waiting to be called. Every connection goes out from the Mac, so there is no port to open, and a message sent while everything is off waits on Telegram's side for up to 24 hours.

## The coding worker (Phase C)

On the Claude Pro plan, Opus delegating to subagents runs out of the 5-hour window long before it ends. Most of those tokens go to implementation, so that is exactly the part moved to the local model:

```mermaid
flowchart LR
  plan["Opus (cloud)<br/>writes the task spec"] --> work["Pi + Qwen4 (local)<br/>implements"]
  work --> review["Sonnet (cloud)<br/>reruns the checks"]
  review -- "findings, up to 2 attempts" --> work
```

The reviewer never trusts the worker's report and reruns the checks itself. Harness and model came from a bake-off on real tasks ([results](docs/results/2026-12-13-phaseC-bakeoff.md)):

| | Gemma 4 | Qwen4 |
|---|---|---|
| Accepted on the first review | 0 of 4 | 4 of 4 |
| Generation speed | 17–30 tok/s | 40–55 tok/s |

With Qwen4, Pi took about 3 minutes per task against 5 to 13 for OpenCode, which was removed. Still open: whether the pattern spends fewer cloud tokens per accepted task than Sonnet alone ([ADR 0005](docs/adr/0005-coding-worker.md)).

## Status

| Phase | State |
|---|---|
| 1–2 · local model and Hermes | ✅ |
| 3 · cloud backup through a ChatGPT subscription | ⏸ postponed, to focus on local |
| 4 · Telegram | 🟡 text and PDF work; image from the iPhone pending |
| C · coding worker | 🟡 measuring against the cloud-only baseline |
| 5–7 · routing, Gmail and Calendar, VPS | not started |

Gates and numbers: [docs/plan.md](docs/plan.md) and [docs/results/](docs/results/).

## Everyday use

Nothing starts on login, because a model that takes 18 GB should not sit in memory by default.

| Command | Effect |
|---|---|
| `kleber on` / `kleber off` | Start everything (model preloaded) / stop and free the memory |
| `kleber status` | What is running |
| `kleber-pi -p "<task>"` | Run a coding task by hand in a repo |
| `make help` | Every target |

The full guide is [docs/operations.md](docs/operations.md).

## Isolation

Everything lives under one private directory, `~/.local-llm`, and `make nuke` removes all of it: no Homebrew, no global `pip`, no `npm -g`. Secrets stay there too, never in this repository, which only holds templates and scripts.

| Component | How to remove |
|---|---|
| oMLX and its Python | `make omlx-uninstall` |
| Hermes Agent | `make hermes-uninstall` (its data stays until `make nuke`) |
| Coding worker | `rm -rf ~/.local-llm/coding ~/.local-llm/bin/kleber-pi` |

## Decisions

| ADR | Decision |
|---|---|
| [0001](docs/adr/0001-deployment.md) | Mac first, packaged to move Hermes to a VPS later |
| [0002](docs/adr/0002-cloud-provider.md) | The cloud comes in through a subscription, as a backup and not as the engine |
| [0003](docs/adr/0003-routing-privacy.md) | Local by default; escalation is explicit, never silent |
| [0004](docs/adr/0004-agent-framework.md) | Hermes Agent as the agent framework |
| [0005](docs/adr/0005-coding-worker.md) | Coding worker: Opus plans, Pi + local model implements, Sonnet reviews |
| [0006](docs/adr/0006-local-model-qwen4.md) | Qwen4-35B-A3B replaces Gemma 4 |
