# Coding tasks: Qwen4 with a paid reviewer against Sonnet alone

Date: 2026-12-24 · MacBook Air M5 on AC power · Qwen4-35B-A3B oQ3e through Pi 1.7.0 (32K context unless stated, 4,096-token reasoning cap) · Sonnet through Claude Code 2.1.358 · runner: `evals/run.py`

Every task was checked before any model ran: it fails as shipped, and passes with its reference solution (one refactoring has none). The workers got a folder without history and could not read the repositories or the solutions. "Accepted" means the hidden tests passed. Dollar figures are API list prices, used to compare tokens; the subscription does not bill them.

## Twelve small bug fixes (Big Agentic Brain, Apache-2.0)

**Qwen4: 11 of 12 accepted, all in one attempt**, 22 to 191 s each (median 41 s). No paid token.

The rejected one (`f5-orig-username-newline`) fixed the cause and also started trimming the input, so `bob` followed by a line break was accepted in silence. The visible tests passed. Sonnet was not run here: that project reports 100% for it, with another harness.

## Five tasks from Lagom

| Task | Sonnet alone | Qwen4, then Sonnet's review |
|---|---|---|
| `parse-hourly`: split a complex function | accepted, 36 s, $0.18 | accepted, 351 s, $0.08 |
| `pin-image`: new tool, tests given | accepted, 22 s, $0.11 | accepted after one review, 832 s, $0.20 |
| `doc-links`: new tool from a specification | accepted, 82 s, $0.28 | accepted, 2,144 s, $0.28; the reviewer still wanted changes |
| `freshness`: silent failure in a check | accepted, 105 s, $0.14 | **rejected**, 1,509 s: three attempts, no file changed |
| `upload-parts`: one setting and a log, four files | accepted, 154 s, $0.23 | hidden tests pass on the second attempt; cut by the clock at 1,209 s, before the gate and the review |

## Reading

- **Correct code in 4 of 5 for Qwen4, 5 of 5 for Sonnet**, which needed one attempt each and 22 to 154 s.
- **No saving yet.** On the first four tasks the reviews cost $0.56, and the rejected task would then go to Sonnet for $0.14: $0.70, the same as Sonnet doing all four. If the change would be reviewed in any case, as Lagom's CI does, only Sonnet's writing is saved.
- **The local model is good at small, closed tasks.** It fails when it has to explore a repository.
- **A full context ends many attempts.** Nine of twelve Lagom attempts stopped because the 32K window was full of reading and reasoning. Pi then ends the run as if the task were done, sometimes without a file.
- **A larger window alone does not fix it.** `freshness` ran once more with 64K: in the 15 minutes of an attempt it made 45 calls, reached 47K tokens, wrote an experiment and never the fix. Memory was no obstacle. With more room it explored more.
- **The review found real defects that the gate missed**, such as a wrong anchor for headings with code and a second, unreadable pin ignored in silence. It also asked for cases outside the specification.
- **Speed fell under sustained load**, from a median of 52 tok/s in the first minutes to about 34 after an hour. Longer prompts explain part of it; the fanless Mac probably the rest.

## Limits

One run per task, and one at 64K, so a different result on a second run would not be a surprise. Five tasks from one repository, with specifications written by the planner that also built the runner. The planner's own tokens are not counted on either side.

## Next

- Specifications that carry the code the worker needs, and smaller tasks: `freshness` first, since it failed at both sizes.
- A limit on exploring: tell the worker to edit early, and stop an attempt that has changed nothing after a number of calls.
- A cheaper review: a review of a small change costs as much as writing it.
- Bonsai 2.5 27B is downloaded and verified, and only gets a speed test: it is dense, and a community run reports 12 tok/s on the same kind of Mac.
