# Plan

Each phase ends at a **gate** with a measurable criterion; the result goes to `docs/results/`.
Nothing paid, no account with write access and nothing exposed publicly without explicit approval.

| Phase | Deliverable | Gate |
|---|---|---|
| 0 | Repo, ADRs, templates | Review |
| 1 ✅ | oMLX + Gemma on the Mac, benchmark | Memory, TTFT, tok/s, tool calling and vision measured (see below) |
| 2 ✅ | Hermes in Docker → oMLX (local only) | Chat, tool call, vision, memory across sessions; container RAM measured |
| 3 ⏸ | Codex OAuth (ChatGPT Go), postponed to focus on local | Login, refresh, delegation of 1 task; quota observed |
| 4 🟡 | Telegram (threads, allowlist) + manual on/off (`make on/off`) | Text ✅ (with threads), PDF ✅; cron reminder fixed, Telegram retest pending; image from the iPhone pending |
| 5 | Routing/privacy, writing skill, web search | Local/auto/cloud modes; prompt injection test |
| 6 | Gmail + Calendar (read-only) | Calendar → email draft flow |
| 7 | Reassess the VPS with real data | ADR 0001 revised |
| C 🟡 | Local coding worker: Opus plans, Qwen4 implements through Pi, Sonnet reviews (ADR 0005) | Bake-off ✅ (Pi + Qwen4, OpenCode removed); pending: cloud tokens per accepted task below the Sonnet-only baseline |
| G 🟡 | `kleber gate`: the same deterministic checks for any repository and model (ADR 0007) | Lagom ✅ (planted defects and real changes, `docs/results/2026-12-24-gate-lagom.md`); coding tasks measured (`docs/results/2026-12-24-coding-tasks.md`): no saving in paid tokens yet; pending: closed specifications and a cheaper review, a second repository without rewriting the core (enlightenviz), the `agentify` skill |

## Phase 1: what to measure

- Real RAM (not file size): idle with the model loaded, during 32K and 64K prefill, peak.
- Cold TTFT (model load) and warm TTFT; prefill tok/s; generation tok/s.
- Throttling: 10 min of continuous load, to see whether tok/s drops.
- Tool calling: Gemma's `<start_function_call>` format → correct OpenAI `tool_calls`, streaming and non-streaming.
- Vision: screenshot via `/v1/chat/completions` with a base64 image.
- Thinking on/off via chat template kwargs.

## Memory estimate (to be validated)

Weights: **15.6 GB** on disk. The KV cache is small for this model (25 of 30 layers use a 1024-token sliding window; the 5 global layers have 2 KV heads): ~1–1.5 GB at 64K, ~2–3 GB at 128K (bf16).
Expected total: **~17–19 GB**. The 12–15 GB target from the original brief is not feasible with any 26B model at 4 bits; the realistic target is "≤ 19 GB without sustained swap". 128K of context comes almost for free.

## Open questions (from the brief): status

| # | Question | Status |
|---|---|---|
| 1 | Gemma QAT × oMLX × Hermes (vision + tools) | Phases 1–2. oMLX has a Gemma parser; Gemma is not on the README's VLM list → test |
| 2 | Context vs memory | Estimated above; measure in Phase 1 |
| 3 | ChatGPT Go via OAuth | Phase 3 (ADR 0002) |
| 4 | Best cloud model on the plan | Phase 3 |
| 5 | Does delegation preserve tools/approvals? | Docs: the child only gets `goal`+`context`, inherits toolsets, no `memory`/`send_message`. Test in Phase 3 |
| 6 | Routing mechanism | ADR 0003 |
| 7 | Is a 2 GB VPS enough? | Official docs: 1 GB min., 2 GB with browser. Measure with `mem_limit: 2g` in Phase 2 |
| 8 | Heavy tools on the Mac with Hermes on the VPS | Only if Phase 7 picks the VPS |
| 9 | Sleep/network/unload | Manual on/off; `sleep 0` already set in pmset; unload after 15 min idle |
| 10 | Desktop + Telegram on the same instance | Phase 4 |
| 11 | Local documents seen from the VPS | Only with a VPS |
| 12 | Gmail/Calendar | Phase 6 |
| 13 | Strict cloud blocking | ADR 0003 (profile without credentials) |
| 14 | Idle/peak resources | Phases 1–2 |
