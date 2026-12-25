# Plan

Each step ends with a measurable result in `docs/results/`. Nothing paid and nothing exposed publicly without explicit approval.

| Step | State | Done when |
|---|---|---|
| Local model served by oMLX | ✅ | Memory, speed and tool calls measured ([results](results/2026-12-06-phase1-omlx.md)) |
| Coding worker: Pi with the local model (ADR 0005) | 🟡 | Paid tokens per accepted task below Sonnet alone. Today: the same ([results](results/2026-12-24-coding-tasks.md)) |
| `kleber gate` (ADR 0007) | 🟡 | Works on Lagom ([results](results/2026-12-24-gate-lagom.md)); pending: a second repository without rewriting the core |
| Model profiles (ADR 0008) | 🟡 | Switch and tests ready; pending: a second real model run through it |
| `kleber report` (ADR 0008) | 🟡 | Works on Lagom ([results](results/2026-12-25-report-lagom.md)) and, unchanged, on enlightenviz, which is too young to judge; pending: a month of use |

## Next, in order

1. **Make the local model pay off:** tasks that carry the code they need, a limit on exploring without editing, and a cheaper review. Measured again on the same tasks.
2. **Second model:** a speed test of Bonsai 2.5 27B, already downloaded. Below 25 tok/s it is discarded.
3. **Second repository:** enlightenviz. The report already works there; the gate needs a container runner first.
4. **Improve from evidence:** the folders and kinds of defect in the report, plus Big Agentic Brain's Harvest over past agent sessions, become proposed changes to a repository's instructions. A person approves them.
5. **A skill that prepares a repository** (`agentify`): proposes its gate profile and what is missing, instead of copying another repository.

The assistant phases (Telegram, mail, VPS) ended with ADR 0008.
