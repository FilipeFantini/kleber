# Phase 2: Hermes v0.23.6 (Docker) → local oMLX

Date: 2026-12-06 · on AC power · Docker Desktop with a 4 GB VM (shared with other containers)

## Result: ✅ gate passed

| Test | Result | End-to-end time |
|---|---|---|
| Container → oMLX via `host.docker.internal` (oMLX on loopback only) | ✅ | — |
| Simple chat | ✅ | ~12 s (includes booting the one-shot container) |
| Tool calling: read `/inbox/reuniao.md` and extract decisions/owners/pending items | ✅ correct, nothing invented | 11 s |
| Vision: PNG invoice (amount, due date, status) | ✅ | 10 s |
| Memory across sessions (preferences → `memories/USER.md`) | ✅ recalled in a new session | — |

## Resources

| Measure | Value |
|---|---|
| Idle container (gateway + cron) | **329 MB** |
| Peak observed in tasks with tools | **426 MB** |
| Configured limit | 2 GB (`mem_limit`) |
| Image | 4.4 GB on disk (includes Playwright's Chromium) |
| Hermes fixed prompt (system + tools) | ~10.5K tokens, reused from the cache across sessions (`cached=10415`) |

**Implication for the VPS:** without the browser, Hermes fits comfortably in a 2 GB VPS.

## Changes made

- Image pinned to `v0.23.6` (version tags use a `v` prefix).
- Toolsets turned off: `image_gen` and `tts` (they would send data to cloud services), `browser` and `computer_use`. The allowlist is in `config/hermes/config.yaml.tmpl`.
- CLI commands go through `docker exec -u hermes` into the running gateway. `docker compose run` starts another gateway on the same data directory, which the docs forbid.

## Notes

- Cosmetic warning on every command: `install out of sync (pnpm…)`. It comes from the official image and is filtered in the Makefile targets.
- Hermes warns that `context_length: 65536` overrides the advertised 256K. This is intentional: it matches the `max_context_window` configured in oMLX.
- Still pending: PDF (Phase 2b, together with the documents skill) and the backend for the `web` tool (Phase 5).

## 2026-12-08: memory guard `balanced` → `aggressive`

With a heavy browser open (~7.5 GB) and the Docker VM (~4.7 GB), `balanced` computed a 13.98 GB ceiling and refused the model (15.26 GB): HTTP 507 for Hermes.
With `aggressive` (1.5–4 GB reserve; may compress half of other apps' active memory), the model loaded with everything open:

| Measure | Value |
|---|---|
| Swap after loading + 2 requests | 273 MB |
| Free memory (memory_pressure) | 28% |
| Cold request after restarting oMLX (battery, Low Power Mode) | 29 s |
| Next request (prefix cache) | 8 s |

If the Mac gets slow: `make omlx-unload`. To go back: change the tier in `scripts/omlx-run.sh` and in `~/.local-llm/omlx/settings.json`.

## 2026-12-08: `make on` preloads the model

The Hermes system prompt is stable per platform (one distinct prompt across all Telegram sessions), and the oMLX SSD prefix cache survives restarts. So after `make on` only the model needs to be preloaded; the ~9.7K-token prompt prefix comes back from the SSD.

| Measure (AC power) | Value |
|---|---|
| `make on` (oMLX + Hermes + model load) | 8 s |
| First answer after `make on` | 9 s end to end (`source=paged cached=9693 suffix=14`) |
| Next answers | 3–5 s |

A warm-up through the Hermes CLI does not help Telegram: the CLI and Telegram system prompts diverge at the platform hint (~1.5K tokens in), so only that first block would be shared.

## 2026-12-08: reminders answered `[SILENT]`

The first reminder from Telegram ("remind me in 5 min to drink water") was created and fired on time, but nothing reached the phone. The job prompt was the bare reminder text ("Beba água agora!"). Hermes wraps cron runs in an instruction that allows `[SILENT]` when there is "nothing new to report", and Gemma chose `[SILENT]`, which suppresses delivery.

Fix: a rule in `SOUL.md` (template in `config/hermes/SOUL.md`) telling the agent to call `cronjob_manage` with a prompt that is an explicit delivery instruction ("Send the user this reminder as your entire reply: …") and to confirm only after the tool call succeeds. Without the tool name, the model once replied "reminder set" without calling any tool. With the rule, a test reminder was created correctly and delivered its text (`response_silent: false`).

Follow-up the same day, from Telegram: the agent stored the prompt as "Lembre o Filipe de cortar as unhas." instead of the prescribed shape. At run time the cron session read it as a request to schedule a reminder, found no `cronjob_manage` tool (cron sessions do not get it) and delivered an error message. A second `SOUL.md` rule for run time ("if the job mentions a reminder, it is due now; reply only with ⏰ + text") was present in the cron session's system prompt and was still ignored. Gemma also sometimes wraps the call in a bogus `tool_call` tool and loses the `action` argument. Conclusion: prompt rules alone do not make reminders reliable with this model. `cron.wrap_response: false` was set so delivered output comes without the "Cronjob Response" header and footer.

## 2026-12-08: deterministic reminders via a `pre_tool_call` hook

`config/hermes/hooks/reminder_hook.py` runs before every `cronjob_manage` call. When a create call looks like a reminder (an explicit reminder phrase or ⏰, or, for one-shot schedules, a short prompt without a task verb), it writes a one-line script that prints `⏰ <text>` and switches the job to `no_agent`. Prompts with task verbs ("check X and let me know", "search Y and send it") still go through the agent.

| Measure | Before (agent run) | After (`no_agent` script) |
|---|---|---|
| Delivered text | depended on the model (`[SILENT]`, error messages) | exactly `⏰ Tirar a roupa da máquina` |
| Cost per reminder | 21–32K prompt tokens, ~14 s of the model | none |

Creating the job still depends on Gemma calling the tool; when that call fails, the error shows up in the chat right away.
