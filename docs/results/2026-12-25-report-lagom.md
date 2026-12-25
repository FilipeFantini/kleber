# `kleber report` on Lagom

Date: 2026-12-25 · 203 merged pull requests since 2026-10-27, 139 of them changed the product · 11 s, no model

| Measure | Value |
|---|---|
| Needed a fix within 14 days | 8 of 115 (7%; likely 4 to 13%) |
| Time until the fix | median 4 days, over 12 changes |
| First CI run passed | 192 of 203 (95%) |

## Checked

- **The tracing agrees with the one origin that is written down.** #250 says "Introduced in #58"; the lines it replaced, traced before that text was read, also point at #58.
- **One change stands out:** #179 was followed by four fixes (#184, #212, #220, #222), all about limits that only real volumes showed. This matches the classification in [lagom#242](https://github.com/FilipeFantini/lagom/issues/242), where run limits are the largest group.
- **11 fixes landed in the same folder**, `data/orchestration/lagom_orchestration`.
- **It runs on a second repository with no change:** enlightenviz, 16 pull requests in 2 s. All were merged in the last days, so none can be judged yet.

## Limits

- 11 of 26 fixes have no known origin, because they only add lines or correct code older than the pull requests. The 7% is probably low.
- Some fixes are not defects: #234 and #236 raised a memory limit before a failure.
- #236 shows a failed gate, which is a false alarm: the commit is older than a file the profile expects.
- Two months of one repository.

## Reading

Coverage and complexity do not explain what escaped in Lagom. The defects came from volumes and from differences between the local and the real environment. A gate that only looks at code would not have caught them, which is why the report follows a change after the merge.
