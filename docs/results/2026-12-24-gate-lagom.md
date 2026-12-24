# `kleber gate` on Lagom: planted defects and real changes

Date: 2026-12-24 · MacBook Air M5, on a shared machine (another session was running Lagom's tests for part of the time) · Lagom at `500ae32` for the planted defects · decision in ADR 0007

## Does it catch defects?

`make gate-prove` plants each defect in a throwaway clone and runs the check meant to notice it. **16 of 16 caught.**

| Defect | Noticed by | Effect |
|---|---|---|
| Logic error in a tool | tools-tests | blocks |
| Inverted comparison in the rule engine | orchestration-tests | blocks |
| Wrong return type | tools-types | blocks |
| Silver keeps every revision of an earthquake (duplicates) | dbt-build | blocks |
| Silver silently drops weak earthquakes | dbt-build | blocks |
| Secret committed; secret committed and then removed | secrets | blocks |
| Link to a file that does not exist | doc-links | blocks |
| Container without a memory limit | resource-budget | blocks |
| File outside the task; acceptance test edited | scope | blocks |
| Test removed; type error silenced; lint rule dropped | weakened-checks | flags |
| Tangled function | complexity | flags |
| Code no test runs | changed-coverage | flags |

The defects were written by the same author as the gate, so this shows that the checks work, not how many defects of real life they would stop.

## Does it raise false alarms?

**Full gate on three merged changes**, all of which had passed CI:

| Change | Verdict | Time | Changed lines a test runs | Flags |
|---|---|---|---|---|
| `d8b747d` portal pages | pass | 121 s | 94% of 297 | 6 edits to tests and CI |
| `13b0631` a year of verdicts | pass | 131 s | 93% of 179 | 2 edits to tests and CI |
| `5768ee3` memory limits | **fail** | 96 s | 89% of 9; 50% of 2 branches | 1 uncovered line |

The failure is a false one. The profile follows today's CI, and that commit is older than one of the scripts it runs. The report did warn that the CI file differed. Old commits need the profile of their time, so replaying history is limited to the measures below.

**Quick measures on the 67 changes since the current layout:** 14 were flagged for edits that touch tests or check settings, all of them real edits, and 4 for complexity. One of the four is `parse_hourly`, at 19, flagged in the pull request that created it: above Lagom's own limit of 15, and merged.

## Do Lagom's tests notice errors?

Small errors were planted in the endurance rule engine (`rules.py`, `aqi.py`, `indices.py`), evenly spread: **the tests caught 33 of 36** (428 possible), in 51 s. The three that escaped:

| Place | Error nobody noticed | Reading |
|---|---|---|
| `aqi.py:77` | PM2.5 cut to 2 decimals instead of 1 | A real gap: the test for it uses 35.49, whose index is 100 either way. Other values differ by one point |
| `indices.py:74` | `cos(3 * gamma)` -> `cos(4 * gamma)` | A small term of the sun's position, within the tests' tolerance |
| `indices.py:147` | `t + rh` -> `t - rh` | Harmless: the sum only asks whether every value is finite |

One useful finding in three is why mutation informs and does not block.

## What the trial corrected in the gate

- A secret committed and then removed left an empty diff, and the gate refused to look. It now scans the commits.
- Test files counted as untested code: a change at 94% showed 61%.
- `type: ignore` in tests raised 6 flags that meant nothing. Flagged changes fell from 20 to 14.
- Mutation reported "0 of 20 caught" for `study.py`, because the profile ran another module's tests. The gate now checks first that the tests load the file.
- Lagom's orchestration suite took 263 s in one process and takes 90 to 117 s in four, with the same 555 tests.
- Four parallel workers shared the dbt manifest that one test file rewrites, and a correct change failed once. The two files that use it now run first, in order. In Lagom itself, `test_environment.py` depends on `test_definitions.py` having run before.

## Limits

- Lagom's `verdicts.py` and `study.py` are outside mutation testing: 30 to 60 s per planted error.
- SQL has its dbt tests, with no measure of how much they prove.
- How the local model works with the gate: `2026-12-24-coding-tasks.md`.
