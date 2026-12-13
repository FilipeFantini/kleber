# Phase C: coding worker bake-off, OpenCode vs Pi with Gemma

Date: 2026-12-13 · on AC power · oMLX 0.8.5, Gemma 4 26B-A4B QAT 4-bit · OpenCode 1.19.6, Pi 1.7.0 · Hermes off (no contention)

Two tasks on the `ofantini.com` repository, each run by both workers from the same spec, headless (`kleber-opencode run`, `kleber-pi -p`), one run at a time. Specs and raw outputs: `~/.local-llm/coding/tasks/`.

- **A:** new article on how reminders are delivered (5 sources, about 500 words).
- **B:** new article on how the first answer arrives in seconds (3 sources, about 500 words).

Acceptance: `npm run build` passes when rerun by the reviewer, every source link points to the right lines at the pinned commit, and no claim goes beyond the sources. Up to two attempts; the second one gets the review findings.

## Results

| Run | Time | Model calls | Prompt tokens | Completion tokens | Outcome |
|---|---|---|---|---|---|
| A · Pi · 1 | 8 s | 2 | 9,907 | 17 | Stopped after one `ls`: Gemma returned an empty turn and Pi ended the run |
| A · Pi · 2 | 35 s | 7 | 62,456 | 398 | Same failure, no file written |
| A · OpenCode · 1 | 583 s | 19 | 326,942 | 9,415 | Build failed (en dash); reported honestly but not fixed; links to lines that do not exist |
| A · OpenCode · 2 | 868 s | 44 | 942,731 | 16,093 | Read/edit loop, none of the findings fixed; stopped by hand |
| B · Pi · 1 | 497 s | 31 | 715,716 | 5,249 | Build passed; 3 of 5 links wrong, one fact inverted |
| B · Pi · 2 | 179 s | 7 | 66,563 | 4,126 | **Accepted** (all four findings fixed) |
| B · OpenCode · 1 | 109 s | 8 | 96,217 | 1,531 | Build failed; the report showed a passing build that ran before the file existed |
| B · OpenCode · 2 | 92 s | 10 | 120,216 | 1,356 | **Accepted** (minor link labels to polish) |

Fixed prompt measured on the first call: Pi ~1.4K tokens on an empty repo, ~4.9K in `ofantini.com` (its `AGENTS.md` is loaded); OpenCode ~7K.

## Reading

- Task A failed on both workers after two attempts and would be escalated. Task B was accepted on both, only after a review round.
- Gemma drafts acceptable prose but does not hold the fine rules (forbidden dashes, exact line ranges) and once reported evidence it had not produced. The reviewer therefore reruns the check itself and never trusts the worker's report.
- Pi's failure mode is the worst one for unattended use: an empty model turn ends the run silently as if the task were done.
- OpenCode was faster on B (3 min 21 s over two attempts vs 11 min 16 s for Pi) but looped for 14 minutes on A.
- A smaller fixed prompt did not make Pi faster: on B's first attempt it took 31 calls and reached 40K tokens of context.

Pending before the decision: the same two tasks with Qwen4-35B-A3B as the model (needs approval to download), since the model, not the harness, is the main limit observed here.

## Round 2: Qwen4-35B-A3B oQ3e (mlx-community, revision `95e250a`)

Same specs and acceptance. oMLX 0.8.5 reinstalled with its `grammar` extra (the Qwen4 tokenizer needs `xgrammar`); model settings: Trust Remote Code (its four Python files are byte-identical to the official `Qwen/Qwen4-35B-A3B` repository), n-gram table offloaded to SSD, MTP on. Footprint after load: 18 GB; load time 6 s.

| Run | Time | Outcome |
|---|---|---|
| A · OpenCode | 325 s | **Accepted on the first pass** |
| A · Pi | 183 s | **Accepted on the first pass** |
| B · OpenCode (infra) | 392 s | Not counted: `small_model` still pointed at Gemma, so oMLX refused to load a second model (HTTP 507); the 8K output limit also cut the call that would write the file. Both settings fixed (no `small_model`, 16K output) |
| B · OpenCode | 997 s | Failed: the oMLX memory guard aborted a request at ~48K tokens of context (process 22.1 GB, hard watermark 21.9 GB). One call had produced 12K tokens, mostly reasoning |
| B · OpenCode, tuned | 764 s | **Accepted on the first pass** (28 calls, 347K prompt tokens, 30K completion, peak context 18.6K) |
| B · Pi, tuned | 170 s | **Accepted on the first pass** (7 calls, 84K prompt tokens, 6.7K completion, peak context 16.8K) |

Generation speed: 40 to 55 tok/s, against 17 to 30 tok/s for Gemma in round 1.

Reading: the quality gap on task A is large (both harnesses accepted first time, where Gemma failed twice on each). The new limit is memory: weights take 18 GB, so on a 32 GB laptop the KV cache of a long agent session reaches the guard at around 45K to 50K tokens, a point Gemma reaches only above 68K.

Tuning for the two last runs, after the memory abort: KV cache quantized to 4 bits (oMLX TurboQuant), reasoning capped at 4,096 tokens per call (`thinking_budget_tokens`), earlier reasoning dropped from the history (`preserve_thinking: false`), and a 32K context limit declared to both workers. No memory abort followed.

## Decision

- **Model for the coding worker: Qwen4-35B-A3B oQ3e.** Four of four runs accepted on the first pass, against none of four for Gemma. Gemma stays as Hermes' model; the two are not loaded together (oMLX refuses the second load), so the worker and Hermes are not used at the same time. Moving Hermes to Qwen4 would need its own test (tools, vision, Portuguese).
- **Harness: Pi.** With the same model and the same acceptance, Pi took 183 s and 170 s against OpenCode's 325 s and 764 s, and on task B used a quarter of the prompt tokens. Its silent stop on an empty model turn was seen only with Gemma; the reviewer reruns every check anyway. OpenCode is removed.

Later the same day Hermes was moved to Qwen4 as well and Gemma was removed: see `2026-12-13-hermes-qwen4.md` and ADR 0006.
