"""Tests of the pull request report: a throwaway repository, no GitHub."""

from __future__ import annotations

import sys
from datetime import UTC, datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "gate"))

from test_gate import WithRepo  # noqa: E402

import history  # noqa: E402
import page  # noqa: E402
from history import Fix, Pull  # noqa: E402

NOW = datetime(2026, 12, 25, tzinfo=UTC)


def pull(number: int, days_ago: float, commit: str = "", title: str = "feat: x",
         declared: int | None = None, files: tuple[str, ...] = ("app/a.py",)) -> Pull:  # fmt: skip
    return Pull(number, title, f"https://x/{number}", NOW - timedelta(days=days_ago), commit,
                "", title.startswith("fix"), declared, list(files))  # fmt: skip


class Tracing(WithRepo):
    def setUp(self) -> None:
        super().setUp()
        self.commit({"app/a.py": "a = 1\n", "README.md": "one\n"})
        self.first = self.commit({"app/a.py": "a = 1\nb = 2\nc = 3\n"})
        self.second = self.commit({"app/a.py": "a = 1\nb = 2\nc = 3\nd = 4\n"})

    def traced(self, fix: Pull) -> Fix:
        known = {1: pull(1, 9, self.first), 2: pull(2, 5, self.second), 3: fix}
        return history.trace(self.repo, fix, history.owners(self.repo, known), known)

    def test_a_fix_points_at_the_change_that_wrote_the_lines(self) -> None:
        commit = self.commit({"app/a.py": "a = 1\nb = 20\nc = 3\nd = 4\n"})
        self.assertEqual(self.traced(pull(3, 1, commit, "fix: b")), Fix(3, 1, "traced"))

    def test_a_named_origin_wins(self) -> None:
        commit = self.commit({"app/a.py": "a = 1\nb = 20\nc = 3\nd = 4\n"})
        fix = pull(3, 1, commit, "fix: b", declared=2)
        self.assertEqual(self.traced(fix), Fix(3, 2, "declared"))

    def test_added_lines_and_prose_blame_nobody(self) -> None:
        commit = self.commit({"app/new.py": "x = 1\n", "README.md": "two\n"})
        self.assertEqual(self.traced(pull(3, 1, commit, "fix: x")), Fix(3, None, "unknown"))

    def test_code_older_than_the_pull_requests_blames_nobody(self) -> None:
        commit = self.commit({"app/a.py": "a = 10\nb = 2\nc = 3\nd = 4\n"})
        self.assertEqual(self.traced(pull(3, 1, commit, "fix: a")), Fix(3, None, "unknown"))


class Reading(WithRepo):
    def test_the_origin_is_read_only_from_a_fix(self) -> None:
        row = {"number": 3, "title": "fix: x", "body": "**Introduced in** #58, which",
               "url": "u", "labels": [], "mergedAt": "2026-12-01T00:00:00Z",
               "mergeCommit": {"oid": "a"}, "headRefOid": "b"}  # fmt: skip
        self.assertEqual(history.pulls([row])[3].declared, 58)
        self.assertIsNone(history.pulls([row | {"title": "feat: x"}])[3].declared)

    def test_product_files(self) -> None:
        for path in ("app/a.py", "Dockerfile", ".github/workflows/ci.yml", "latest/x.py"):
            self.assertTrue(history.product(path), path)
        for path in ("docs/x.py", "tests/a.py", "a/test_b.py", "uv.lock", "README.md", "a.test.ts"):
            self.assertFalse(history.product(path), path)

    def test_first_ci_is_the_first_commit_and_a_repeat_is_a_failure(self) -> None:
        row = {"number": 1, "headRefName": "b", "createdAt": "2026-12-01T10:00:00Z",
               "mergedAt": "2026-12-01T12:00:00Z"}  # fmt: skip
        old = {"headBranch": "b", "headSha": "0", "createdAt": "2026-11-01T10:00:00Z",
               "conclusion": "failure", "attempt": 1}  # fmt: skip
        good = old | {"headSha": "1", "createdAt": "2026-12-01T10:01:00Z", "conclusion": "success"}
        late = old | {"headSha": "2", "createdAt": "2026-12-01T11:00:00Z"}
        self.assertEqual(history.first_ci([row], [late, good, old]), {1: "pass"})
        self.assertEqual(history.first_ci([row], [good | {"attempt": 2}]), {1: "fail"})
        self.assertEqual(history.first_ci([row], [old]), {})


class Numbers(WithRepo):
    def test_only_changes_old_enough_are_judged(self) -> None:
        found = {p.number: p for p in (
            pull(1, 40), pull(2, 40), pull(3, 40), pull(4, 5), pull(5, 40, files=()),
            pull(6, 40, title="fix: same moment"), pull(7, 2, title="fix: late"),
        )}  # fmt: skip
        fixes = [Fix(6, 1, "traced"), Fix(7, 1, "traced"), Fix(7, 2, "traced")]
        history.link(found, fixes)
        self.assertEqual(found[1].days_to_fix, 0)  # the first fix, even when it is immediate
        n = history.summary(list(found.values()), fixes, NOW, 90)
        # #2 was fixed after 38 days: fixed, but outside the period every change is given.
        self.assertEqual((n["escaped"], n["judged"], n["changes"]), (1, 4, 6))
        self.assertEqual(found[4].state(NOW), "young")

    def test_the_interval_is_wide_with_few_cases(self) -> None:
        low, high = history.wilson(8, 115)
        self.assertAlmostEqual(low, 0.0357, 3)
        self.assertAlmostEqual(high, 0.1313, 3)
        self.assertEqual(history.wilson(0, 0), (0.0, 1.0))

    def test_the_page_escapes_titles_and_survives_an_empty_repository(self) -> None:
        bad = pull(1, 1, title="feat: <script>x</script>")
        text = page.render("r", history.summary([bad], [], NOW, 90), [bad], NOW, 5)
        self.assertNotIn("<script>", text)
        self.assertIn("No change was merged", page.render(
            "r", history.summary([], [], NOW, 90), [], NOW, 5))  # fmt: skip
