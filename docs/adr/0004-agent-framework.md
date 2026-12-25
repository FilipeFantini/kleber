# ADR 0004: Agent framework: Hermes Agent

Status: **superseded by [ADR 0008](0008-coding-harness-only.md)** · 2026-12-25. Kept as a dated record.

## Requirements that weigh the most

Native Telegram gateway, cron, persistent memory, skills, ChatGPT subscription OAuth, a local OpenAI-compatible endpoint, an arm64 Docker image light enough for 2 GB, and real control over tools and approvals.

## Options

| Option | Pros | Cons |
|---|---|---|
| **Hermes Agent** | Everything above is native. Skills follow the agentskills format (a `SKILL.md` skill works without conversion). `fallback_providers`, `auxiliary.*` and `delegation` are separate, which makes it possible to guarantee local-only through configuration. Official arm64 image, and oMLX has its own integration (`omlx launch hermes`) | Fixed 64K minimum context. The project moves very fast (almost daily releases, with reported regressions), so the version has to be pinned. Large surface |
| OpenClaw | Bigger ecosystem | Node and heavier. Worse security track record (Jan/2026 audit: 512 vulnerabilities, 8 critical; malicious skills in the marketplace). Sandbox off by default |
| Custom (Pydantic AI / LangGraph + Telegram bot) | Full control, minimal | Memory, cron, gateway, approvals and compression would have to be reimplemented, i.e. months of work to reach what Hermes already delivers |
| Open WebUI / LibreChat | Good interface via Tailscale | They are chat interfaces, not agents with cron, memory and a gateway |

## Decision

Hermes. The exit cost is low by design: the model sits behind an OpenAI-compatible endpoint, skills use an open format and the data lives in a single directory.

## Mitigations

- The image tag is pinned (`vX.Y.Z`), never `latest`, and updates are deliberate, always with `make backup` first.
- Any third-party plugin or skill is reviewed before installation.
- The choice will be reassessed if the 64K minimum or regressions get in the way of local use.
