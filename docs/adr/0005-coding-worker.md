# ADR 0005: Local coding worker (planner → worker → reviewer)

Status: **accepted: Pi with Qwen4-35B-A3B (bake-off in `docs/results/2026-12-13-phaseC-bakeoff.md`)** · 2026-12-13 (revised 2026-12-24)

## Context

On the Claude Pro plan, an Opus session that delegates to subagents (even Sonnet ones) reaches the 5-hour usage limit well before the window ends. The bulk of those tokens is spent while implementing: reading files, editing, running tests and fixing. Planning and reviewing are comparatively small.

The goal is not to drop the subscription but to make it last longer, accepting slower turnaround. A local model (Gemma at the time, Phases 1–2) already served Hermes through oMLX, so the same endpoint can serve a coding agent at no extra cost.

## Pattern

1. **Planner (cloud, Opus):** turns a request into tasks small enough for the local model, each with target files, acceptance criteria and a check command.
2. **Worker (local, Qwen4 on oMLX):** implements one task in its own worktree and returns a short report.
3. **Reviewer (cloud, Sonnet or Opus):** reads the report, the diff stat, the check output and, only when needed, parts of the diff. It never reads the worker's transcript.
4. **Escalation:** at most two worker attempts per task, then the task goes to Sonnet.

The contract between roles is a set of files (task spec, report), not a tool, so any agent can take any role: Codex as planner, a local model as worker, and so on.

## Options for the worker harness

| Option | Pros | Cons |
|---|---|---|
| **OpenCode** | Full coding harness (LSP, plan mode, subagents); native T3 Code provider | Fixed prompt of ~7K tokens; first local call 23 s on a cold prefix |
| **Pi** | Fixed prompt of ~1.4K tokens; native T3 Code provider (RPC mode) | Minimal by design: fewer built-in safeguards and tools |
| Hermes | Already running | Built as a personal assistant, not a coding agent; Docker sandbox away from the repos |
| Claude Code through a proxy to Gemma | One harness for every role | Fragile, and it mixes subscription traffic with a third-party proxy |

Using the Claude subscription inside a third-party harness (for example OpenCode) is ruled out: the planner and reviewer stay in Claude Code, which T3 Code runs.

## Decision

Orchestration runs in **T3 Code**: Opus plans and calls `delegate_task` for the worker (the Pi provider pointed at oMLX) and again for the reviewer. Pi is installed pinned and isolated under `~/.local-llm/coding/pi` (`make coding-install`).

The bake-off settled two things:

- **Model: Qwen4-35B-A3B oQ3e**, not Gemma. Gemma had no task accepted on the first pass in four runs; Qwen4 had four of four. Hermes moved to Qwen4 too afterwards (ADR 0006).
- **Harness: Pi**, not OpenCode. With Qwen4, Pi finished each task in about 3 minutes against 5 to 13 for OpenCode, with a quarter of the prompt tokens on the longer task. OpenCode was uninstalled and its target, config and wrapper removed.

Qwen4 needs its own oMLX settings to fit next to everyday apps on 32 GB: 4-bit KV cache, a 4,096-token reasoning cap per call, earlier reasoning dropped from the history, and a 32K context declared to the worker. Without them a long session was aborted by the oMLX memory guard at about 48K tokens.

## Bake-off criteria

Same tasks, same model, same specs:

- Share of tasks accepted on the first review.
- Wall-clock time per task.
- Local tokens per task (prompt, completion, cached).
- Behaviour in T3 Code: does `delegate_task` return a usable result, and are cancellation and worktrees respected?

## Metrics (all tasks, after the bake-off too)

Every task records:

- **Estimated size before starting**, by observable scope, plus the planner's prediction of worker minutes and local tokens. Provisional bands, recalibrated after the bake-off:

  | Size | Scope | Worker time (prediction) |
  |---|---|---|
  | S | 1 file, ≤ 50 changed lines | ≤ 5 min |
  | M | ≤ 3 files, ≤ 200 changed lines | ≤ 20 min |
  | L | ≤ 6 files, ≤ 500 changed lines | ≤ 60 min |

  Anything larger is split. Scope defines the size because it can be checked against the diff afterwards; time and tokens are predictions to be compared with what happened.
- **Cloud usage per role** (planner and reviewer): input, output, cache read and cache write tokens, plus an API-price equivalent, so that Opus and Sonnet tokens are comparable.
- **Local usage**: prompt, completion and cached tokens from the oMLX log.
- Wall clock, worker attempts and outcome: accepted on the first pass, accepted after a retry, escalated or abandoned.

Derived figures: cloud tokens per accepted task by size, local share of tokens, first-pass acceptance, escalation rate. The token bands per size come from the observed distribution (median and p90 after at least five tasks per size), not from guesses.

### Logging

Usage is collected from files the tools already write, never estimated by a model:

| Source | What it gives |
|---|---|
| Claude Code transcripts (`~/.claude/projects/*/<session>.jsonl`) | Per message: model, input, output, cache read and cache write tokens |
| Worker session files (Pi: `~/.local-llm/coding/pi/agent/sessions/*.jsonl`) | Per call: prompt, completion and cached tokens |
| oMLX log | Per request: prompt and completion tokens, TTFT, tok/s (cross-check) |
| `git diff --numstat` of the task branch | Files and lines changed, to check the size estimate |

What the tools do not log (size, predictions, outcome, attempts and which session played which role) goes into one file per task under `~/.local-llm/coding/tasks/` (data stays out of the repo): the task spec written by the planner, with the review verdict appended at the end. Analysis is a separate project that reads these sources; nothing is aggregated in the loop, so the planner spends no tokens on accounting.

Retention matters more than collection: Claude Code deletes transcripts after `cleanupPeriodDays` (30 days by default), so that setting has to be raised for the data to outlive the month.

The baseline is the same kind of task done by Sonnet alone. If the pattern does not cut cloud usage per accepted task, it is not worth its latency.

## Consequences

- A new component next to Hermes: Hermes is the personal assistant; the coding worker serves the repos. Both share oMLX and the single loaded model, so concurrent use slows both.
- Worker runs need RAM for the model (18 GB plus the KV cache) on top of the editor and build tools.
- The planner has to write tighter specs than it would for itself; that effort counts as cloud usage.

## Revision 2026-12-24: measured on code

The bake-off used two articles, not code. On coding tasks ([results](../results/2026-12-24-coding-tasks.md)) Qwen4 solved 11 of 12 small bug fixes and 4 of 5 Lagom tasks; Sonnet alone solved the five in one attempt each. The reviews cost as much in paid tokens as Sonnet writing the code, so the pattern **does not save yet**.

Until a new measurement says otherwise: small, closed tasks go to the local model; tasks that need exploring a repository are split first or go to Sonnet.
