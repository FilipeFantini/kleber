# ADR 0002: Cloud provider via subscription

Status: **superseded by [ADR 0008](0008-coding-harness-only.md)** · 2026-12-25. Kept as a dated record.

## Decision

The cloud comes in through a **ChatGPT subscription, using Hermes' native `openai-codex` provider**. The idea is to use a subscription that would be paid for anyway, with no paid API and no extra credits.

The cloud is the **backup, not the engine**. The project exists precisely to get the most out of the local model (ADR 0003): if everything went to the cloud, using ChatGPT directly would be enough.

## Rejected options

| Option | Reason |
|---|---|
| Claude Pro | Anthropic OAuth in Hermes requires Claude Max plus extra credits; Pro is not supported. Unofficial workarounds are out of the question. |
| Gemini via Antigravity | Unofficial integration. Only to be reassessed if Codex fails. |

## Revision 2026-12-08: ChatGPT Go instead of Plus

The first version of this ADR used ChatGPT Plus and rejected Go, since Plus was available. However, keeping two ~€20 subscriptions (Claude and ChatGPT) is not worth it, and the plan became replacing Plus with **ChatGPT Go**.

According to OpenAI's help center, Go includes Codex, but with "limited access". Codex Cloud may not be included, which is not a problem because Hermes does not depend on it: it uses the Codex backend via OAuth.

The impact is a much smaller quota, which ends up reinforcing ADR 0003 (the cloud is the exception). Phase 3 is postponed so the current focus can stay on exercising the local model only.

## To validate in Phase 3 (already on Go)

- Device code login (must be enabled in ChatGPT's security settings) and token refresh over several days.
- The account's actual model list in `hermes model` and the quota actually available.
- Tool calling, vision and delegation via `openai-codex`.
- Known bug: `SSL: UNEXPECTED_EOF_WHILE_READING` on device login with OpenSSL 3.5+ (workaround via `OPENSSL_CONF`).

No upgrade, paid API or credits without explicit approval.
