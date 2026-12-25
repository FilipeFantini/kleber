# ADR 0001: Deployment: Mac first, hybrid final target with a dedicated VPS

Status: **superseded by [ADR 0008](0008-coding-harness-only.md)** · 2026-12-25. Kept as a dated record.

## Context

The available hardware is a MacBook Air M5 with 32 GB, fanless, which is also the everyday personal computer. In other words, the assistant shares memory and battery with everything else.

On the agent side, Hermes requires at least 64K of context and runs well in a container (`nousresearch/hermes-agent`, arm64). Its docs recommend 1 GB of RAM at minimum and 2–4 GB in general, with 2 GB as the minimum when the browser is used.

The Telegram gateway uses long-polling, which only opens outbound connections. Nothing needs to be exposed publicly.

The initial goal was to have the agent "in the palm of the hand" even with the Mac turned off. If a VPS is used, it will be a new, cheap (~2 GB) one dedicated to the project; existing servers are out of scope.

## Options

**A — everything on the Mac.** Hermes in Docker and native oMLX. No cost at all, but with the lid closed the Mac sleeps and, with that, Telegram and cron stop. It does not meet the availability goal.

**B — Hermes on a VPS, oMLX on the Mac via Tailscale.**
- (+) Telegram and cron available 24/7, with memory and skills centralized in one place.
- (−) With the Mac off, only the cloud model is left (the policy is in ADR 0003).
- (−) Memory, OAuth tokens and history move to the VPS, which requires disk encryption, proper permissions and patching.
- (−) Mac files are not reachable without an extra mount or sync.

## Decision

1. **Phases 1–6 run on the Mac (option A)**, packaged to migrate without rework: the same `compose.yaml`, data in a single directory (`~/.local-llm/hermes`), a configurable oMLX URL and the container capped at `mem_limit: 2g`.
2. **The final target is option B**, with a new, dedicated 2 GB VPS, contracted only after approval and once:
   - the Hermes peak measured in the container stays below ~1.4 GB without the browser (the rest is headroom for the OS and Docker);
   - the "Mac down → cloud" policy from ADR 0003 is implemented and tested.
3. Browser automation does **not** run on the 2 GB VPS. If it is needed, it runs on the Mac.

## Consequences

- Docker Desktop on the Mac is only the development environment. On the VPS, native Docker Engine runs the same compose file, so the Docker Desktop VM memory limit does not affect portability.
- During the migration, oMLX will need to listen on the Mac's Tailscale IP, with an API key and an ACL restricted to the VPS.
- Availability test: with the Mac asleep, the VPS answers through the cloud within the policy, or refuses requests marked as local-only.

## Revision 2026-12-08

In the Mac phase, the assistant is started and stopped manually (`kleber on` / `kleber off`, a thin wrapper over `make on` / `make off` that also opens Docker Desktop): nothing starts on login, because the Mac is also used for work unrelated to the project. Messages sent to the bot while everything is off are kept by Telegram and answered on the next `make on`.
