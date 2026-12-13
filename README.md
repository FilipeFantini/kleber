# kleber

A local-first personal assistant: **Hermes Agent** (orchestration) + **oMLX** serving
**Qwen4-35B-A3B (oQ3e)** on a MacBook Air M5 (Gemma 4 until 2026-12-13, ADR 0006), with controlled escalation to a
cloud model through a ChatGPT subscription (Codex OAuth) and access from the iPhone via Telegram.

Status: **Phases 1–2 done; Telegram is live (Phase 4 in progress); local coding worker (Pi + Qwen4) chosen in Phase C, measuring against the cloud-only baseline.** Start and stop with `kleber on` / `kleber off` from any folder (or `make on` / `make off` in the repo). Day-to-day commands: [docs/operations.md](docs/operations.md). See also [docs/plan.md](docs/plan.md) and [docs/results/](docs/results/).

## Isolation principle

Everything installed must be removable with a few commands, without leftovers spread around the system.

Single root: **`~/.local-llm`** (700). `make nuke` removes everything.

| Component | Where it runs | Where it lives on disk | How to remove |
|---|---|---|---|
| Python + oMLX | native (Metal); pinned official wheel (sha256) in a `uv` venv; its own launchd job | `~/.local-llm/runtime/`, `~/.local-llm/bin/` | `make omlx-uninstall` |
| Model + SSD KV cache + settings | — | `~/.local-llm/omlx/` (`--base-path`) | `rm -rf ~/.local-llm/omlx` |
| Hermes Agent | Docker container (`deploy/mac/compose.yaml`) | `~/.local-llm/hermes/` (memory, skills, cron, config, secrets) | `make hermes-uninstall` |
| Coding worker (Pi) | Native, started by T3 Code or `kleber-pi` | `~/.local-llm/coding/` | `rm -rf ~/.local-llm/coding ~/.local-llm/bin/kleber-pi` |
| Local secrets | — | `~/.local-llm/omlx.key`, `hermes/.env`, `hermes/auth.json` (600) | — |
| This repo | — | templates and scripts, **no secrets and no data** | — |

Outside the root there is only a shim that oMLX creates in `~/.omlx/bin` (removed by `make omlx-uninstall`). The launchd job lives in `~/.local-llm/launchd`, outside `LaunchAgents`, so nothing starts on login: it is turned on and off with `make on` / `make off`. No Homebrew: the oMLX formula would pull `rust` and `python@3.11` into the system.

Why Hermes runs in Docker even on the Mac:
- none of Hermes' Python/Node/Chromium ends up on the system;
- the agent's terminal and file tools only see what is mounted into the container (a real permission boundary, not just an instruction in the prompt);
- `mem_limit: 2g` on the container measures in practice whether a 2 GB VPS would be enough;
- moving to a VPS = copying `~/.local-llm/hermes/` and starting the same compose file.

The model does not go into Docker, since it needs Metal and unified memory.

## Layout

```
config/hermes/   example config.yaml and .env (rendered to ~/.local-llm/hermes)
config/coding/   coding worker (Pi) config, rendered to ~/.local-llm/coding by `make coding-install`
config/omlx/     oMLX notes and tuning
deploy/mac/      Hermes compose file for the Mac
deploy/vps/      (future) compose/manifest for a VPS
docs/adr/        architecture decisions
docs/results/    measurements and acceptance test results
scripts/         scripts used by the Makefile
tests/acceptance acceptance test scripts
```

## Usage

```sh
make help
```
