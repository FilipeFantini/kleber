# ADR 0006: Local model: Qwen4-35B-A3B replaces Gemma 4

Status: **accepted** · 2026-12-13

## Context

Gemma 4 26B-A4B QAT 4-bit was chosen in Phase 1 because it fitted 16 to 18 GB on the 32 GB laptop and handled tools, vision and Portuguese. The coding worker bake-off (ADR 0005) then compared it with Qwen4-35B-A3B on the same tasks: Gemma had none of four runs accepted on the first pass, Qwen4 four of four, while generating about twice as fast.

Keeping both models costs disk (15 GB plus 29 GB) and means Hermes and the coding worker cannot be on at the same time, since the two do not fit in memory together.

## Options

| Option | Pros | Cons |
|---|---|---|
| Gemma for Hermes, Qwen4 for the worker | Hermes stays on a model tested over a week | Two models on disk; one or the other in memory; each switch is a reload |
| **Qwen4 for both** | One model; Hermes and worker can run together; better at tools in the bake-off | Needs Trust Remote Code and four memory settings; 2 GB more RAM at rest |
| Gemma for both | Already tuned | Failed the coding tasks |

## Decision

Qwen4-35B-A3B oQ3e (`mlx-community/Qwen4-35B-A3B-oQ3e-mtp`, pinned revision `95e250a`) serves both Hermes and the coding worker. It passed the Phase 2 gate again before Gemma was deleted (`docs/results/2026-12-13-hermes-qwen4.md`). `make model-pull` downloads it by default.

The model's tokenizer is Python code shipped in the model repository, so Trust Remote Code is on for this model only. Its four Python files were checked to be byte-identical (same git blob ids) to the official `Qwen/Qwen4-35B-A3B` repository; a new revision is not pulled without repeating that check.

## Consequences

- 18 GB at rest, up to about 21 GB with a prompt far above Hermes' 64K window; this holds only with the 4-bit KV cache and the reasoning settings in `docs/operations.md`.
- oMLX is installed with its `grammar` extra (`xgrammar`), which the tokenizer imports.
- The articles and results written before 2026-12-13 describe Gemma; they stay as dated records.
