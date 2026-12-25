# ADR 0008: Kleber is a coding harness: swappable model, gate and report

Status: **accepted** · 2026-12-25 · supersedes ADRs 0001, 0002, 0003 and 0004

## Context

Kleber began as a personal assistant (Hermes on Telegram, reached from an iPhone, later on a VPS) and grew a coding worker and a quality gate. The assistant side is no longer relevant to the owner. It also carried most of the parts: Docker, a gateway, reminders, routing and mail phases that never started.

What is used is narrower: a local model that writes code, and checks that say whether the code is good, whoever wrote it.

## Decision

1. **Scope:** a local coding agent, a quality gate for one change, and a report on how merged changes turned out. The assistant leaves the repository, and its data and image were deleted from the Mac on the same day.
2. **A model is one file** in `models/`. `kleber model <name>` makes it active: it unloads the previous one and writes Pi's configuration. Any OpenAI-compatible server works through the same file.
3. **`kleber report` reads git and GitHub** and writes one page and one JSON file per repository. It needs no profile, so it works on a repository Kleber has never seen. No model takes part.

### What the report measures

| Question | Measure | Why this one |
|---|---|---|
| Did the change hold? | Share of changes that a later fix corrected within 14 days, with its interval | The outcome, not a proxy. A fixed period makes weeks comparable |
| How long does a defect live? | Median days until the fix | |
| Was it ready when opened? | First CI run passed | Rework that never reaches `main` |
| Is there evidence? | Share of changes the gate checked, coverage of the new lines, what was flagged | |
| Where to look next? | Folders that fixes touch most | |

A fix names its origin with `Introduced in #123`, a line Lagom already asks for. Without it, the lines the fix replaced point at the pull request that wrote them.

### What is left out

- **Lines, commits and pull requests per week as merit.** An agent produces any number of them.
- **A single score.** It would hide a security failure behind good coverage (ADR 0007).
- **A ranking of people or models.** The cases are few and the tasks differ.

## Options for the report

| Option | Why not |
|---|---|
| A hosted service (SonarQube Cloud, Codecov) | An account, and code sent out |
| A dashboard server | One more thing to keep running, for a page that changes when a pull request merges |
| **A file generated on demand** | Chosen: no server, opens anywhere, and an agent reads the JSON |

## From Big Agentic Brain (Apache-2.0)

Used: the format of the coding tasks, twelve of its tasks (downloaded, not copied), and its Wilson interval, so a rate over few cases shows how uncertain it is.

Candidates: **Harvest**, which finds in past agent sessions the errors that were then solved, as the source of improvements to a repository's instructions; and the shared memory itself, once a measurement on these repositories shows that a task needs it.

## Consequences

- Fixes that only add lines have no origin unless they name it. In Lagom that was 11 of 26, so the rate is probably low; the page says so.
- A `fix` is recognised by its title or the `bug` label. A repository without either convention shows no fixes, which is not the same as no defects.
- Only GitHub is supported, through `gh`.
- `gate/` keeps its name and now holds the report too.
