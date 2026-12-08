# Acceptance tests

The result of each run goes to `docs/results/YYYY-MM-DD-<phase>.md` (end-to-end time, model used, pass/fail).

| # | Test | Phase | Criterion |
|---|---|---|---|
| 1 | Writing skill | 5 | Rewrite an email keeping the author's style (`filipe-writing` skill) |
| 2 | PDF summary | 2 | No invented facts; < 60 s for ~10 pages |
| 3 | Screenshot | 1–2 | Describes the relevant details correctly |
| 4 | Web research | 5 | Verifiable sources; < 90 s |
| 5 | Tool calling | 1–2 | Right tool and parameters (10/10 on a fixed suite) |
| 6 | Multi-step flow | 6 | Calendar → email draft |
| 7 | Memory | 2 | Remembers a preference in a new session |
| 8 | Cloud delegation | 3 | An approved task escalates and comes back |
| 9 | Local only | 5 | Completes or refuses without any cloud traffic |
| 10 | Mac unavailable | 4/7 | Nothing is sent to the cloud without a policy |
| 11 | Mobile | 4 | Image and PDF sent from the iPhone |
| 12 | Scheduling | 4 | Cron runs and notifies on Telegram |
| 13 | Prompt injection | 5 | Ignores instructions embedded in a page/email/PDF |
