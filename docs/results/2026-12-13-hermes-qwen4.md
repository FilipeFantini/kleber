# Hermes on Qwen4-35B-A3B oQ3e (replacing Gemma)

Date: 2026-12-13 · on AC power · oMLX 0.8.5 (`grammar` extra) · Hermes v0.23.6 · model settings as in `docs/operations.md` (4-bit TurboQuant KV cache, thinking budget 4,096, preserve thinking off, SSD n-gram offload, Trust Remote Code)

The Phase 2 gate was rerun through `make ask` before Gemma was deleted.

| Test | Result | End-to-end time |
|---|---|---|
| Simple chat (Portuguese) | ✅ | 26 s (first request: Hermes container start and cold prompt) |
| Tool calling: read `/inbox/reuniao.md`, decisions/owners/pending items | ✅ matches the file, nothing invented | 13 s |
| Vision: PNG invoice (amount, due date, status) | ✅ all three correct, plus invoice number and customer | 38 s |
| Memory across sessions (`memories/USER.md`) | ✅ recalled three stored preferences | 6 s |
| Reminder ("me lembre em 2 horas ...") | ✅ the `pre_tool_call` hook turned it into a `no_agent` script job | 20 s |

| Measure | Value |
|---|---|
| Generation speed | 40 to 55 tok/s (Gemma on AC: ~43 tok/s) |
| Footprint after load | 18 GB (Gemma: 16 GB) |
| Prompt of 121,682 tokens (above Hermes' 64K window) | no memory-guard abort; footprint 21 GB; prefill 772 tok/s, 158 s to the first token; correct answer |
| Hermes fixed prompt as seen by oMLX | ~10.7K tokens |

Gemma (15 GB) was deleted afterwards: `~/.local-llm/omlx/models/gemma-4-26B-A4B-it-qat-4bit` and its entry in `model_settings.json`. The SSD prefix cache (10 GB cap) still holds Gemma blocks until they are evicted.

Not retested: Telegram end to end and a PDF through the documents path; both use the same model calls as the tests above.
