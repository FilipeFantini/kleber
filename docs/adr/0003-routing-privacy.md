# ADR 0003: Model routing and privacy

Status: **superseded by [ADR 0008](0008-coding-harness-only.md)** · 2026-12-25. Kept as a dated record.

## Principles

0. **The project's goal is to maximize use of the local LLM.** Every trip to the cloud is a justified and logged exception. The success metric is the % of requests served locally.
1. **Local by default.** With the Mac available, the local model answers everything that is not explicitly escalated. Before escalating, local adjustments should be exhausted (thinking on, a better prompt or skill, more context).
1b. **Mac unavailable (VPS phase):** the cloud answers to keep the agent reachable, except for requests or content marked as local-only, which are refused or queued until the Mac is back.
2. **Explicit escalation, never silent.** Availability fallback is different from quality escalation. An oMLX failure never sends data to the cloud unless the policy allows it.
3. **No cloud router.** Letting the cloud classify requests was rejected, because it costs quota and latency and, on top of that, sends the content out just to decide where it should go.
4. **Native Hermes mechanisms come first**, before any custom code.

## Available native mechanisms (confirmed in the docs)

| Need | Mechanism |
|---|---|
| Manual switch | `/model` in the chat (CLI and Telegram) |
| Delegate a hard task to the cloud | `delegate_task` + `delegation.provider/model` pointing to `openai-codex` |
| Fallback when unavailable | `fallback_providers` (per turn, at most once per turn) |
| Auxiliary tasks (vision, compression, titles, approval) | `auxiliary.<task>.provider`. **By default they go to the main model**, but `fallback_chain` and `fallback_providers` can take them to the cloud |
| Cron | `cron.model` / `cron.model_provider` (pinned jobs do not inherit fallback) |
| Isolated profiles | Hermes profiles (separate `HERMES_HOME`) |

## Proposed modes (via Hermes profiles)

| Mode | Implementation |
|---|---|
| **Local only** | A `local` profile with `fallback_providers: []`, `delegation.fallback_providers: []`, `auxiliary.*` pinned to oMLX without `fallback_chain`, and no `openai-codex` credential in `auth.json`. The guarantee comes from the missing credential, not from an instruction to the model. |
| **Automatic** (default) | The local model as main, delegation to Codex allowed and no `fallback_providers` pointing to the cloud. In other words, with the Mac down the error is visible and nothing leaks. |
| **Cloud preferred** | `/model` to Codex for the session. |
| **Manual** | `/model` at any time. |

Open question: do profiles share memory and skills? If they don't, "local only" becomes a separate agent. This will be assessed in Phase 5.

## Logging

Hermes' `logs/tool_calls.log` and `/usage` should be enough to know which model served each request; a custom log will only be created if they are not. Under no circumstances may logs contain document content.
