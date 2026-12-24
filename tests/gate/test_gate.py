"""The gate's own tests: a throwaway repository per test, no network, no tool to install."""

from __future__ import annotations

import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

GATE = Path(__file__).resolve().parents[2] / "gate"
sys.path.insert(0, str(GATE))

import commands  # noqa: E402
import measures  # noqa: E402
import profiles  # noqa: E402
from repo import Diff, GateError, checkout, is_dirty  # noqa: E402
from results import Result, as_json, as_markdown, verdict  # noqa: E402

CHECK = '[[check]]\nid = "{id}"\npaths = ["{paths}"]\nrun = "true"\nfix = "x"\n'


class WithRepo(unittest.TestCase):
    def setUp(self) -> None:
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.tmp = Path(folder.name).resolve()
        self.repo = self.tmp / "repo"
        self.repo.mkdir()
        self.git("init", "-q", "-b", "main")

    def git(self, *args: str) -> str:
        identity = ["-c", "user.name=t", "-c", "user.email=t@example.com"]
        done = subprocess.run(["git", "-C", str(self.repo), *identity, *args],
                              check=True, capture_output=True, text=True)  # fmt: skip
        return done.stdout.strip()

    def commit(self, files: dict[str, str | None]) -> str:
        for name, text in files.items():
            path = self.repo / name
            if text is None:
                path.unlink()
            else:
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text(text)
        self.git("add", "-A")
        self.git("commit", "-q", "--allow-empty", "-m", "x")
        return self.git("rev-parse", "HEAD")

    def diff(self, before: dict[str, str], after: dict[str, str | None]) -> Diff:
        base = self.commit(before)
        return Diff.between(self.repo, base, self.commit(after))


class TheDiff(WithRepo):
    def test_changed_lines_are_those_of_the_new_file(self) -> None:
        diff = self.diff({"a.py": "1\n2\n3\n4\n"}, {"a.py": "1\nnew\n3\n4\n5\n"})
        self.assertEqual(diff.changed_lines(diff.changes[0]), {2, 5})

    def test_content_that_looks_like_a_header_is_not_one(self) -> None:
        diff = self.diff({"a": "x\n"}, {"a": "x\n@@ -1 +90 @@\n"})
        self.assertEqual(diff.changed_lines(diff.changes[0]), {2})

    def test_a_rename_reports_both_names_and_only_its_edits(self) -> None:
        body = "".join(f"line {i}\n" for i in range(30))
        diff = self.diff({"old é.py": body}, {"old é.py": None, "new.py": body + "more\n"})
        self.assertEqual(diff.paths, ["new.py", "old é.py"])
        self.assertEqual(diff.changed_lines(diff.changes[0]), {31})

    def test_the_base_is_where_the_branch_left_main(self) -> None:
        start = self.commit({"a": "1"})
        self.git("checkout", "-q", "-b", "work")
        self.commit({"b": "1"})
        self.git("checkout", "-q", "main")
        self.commit({"c": "1"})
        diff = Diff.between(self.repo, "main", "work")
        self.assertEqual((diff.base, diff.paths), (start, ["b"]))

    def test_a_checkout_leaves_the_repository_as_it_was(self) -> None:
        head = self.commit({"a": "1"})
        checkout(self.repo, head, self.tmp / "tree")
        (self.tmp / "tree" / "a").write_text("2")
        self.assertFalse(is_dirty(self.repo))
        self.assertEqual(self.git("worktree", "list").count("\n"), 0)

    def test_an_unknown_commit_is_an_error(self) -> None:
        self.commit({"a": "1"})
        with self.assertRaises(GateError):
            Diff.between(self.repo, "nowhere", "HEAD")


class TheProfile(unittest.TestCase):
    def load(self, text: str) -> profiles.Profile:
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "p.toml"
            path.write_text('name = "p"\nbase = "main"\nnot_covered = []\ntests = []\n' + text)
            return profiles.load(path)

    def test_a_misspelt_key_is_an_error(self) -> None:
        with self.assertRaisesRegex(GateError, "pathes"):
            self.load(CHECK.format(id="a", paths="**") + 'pathes = ["x"]\n')

    def test_a_profile_without_checks_is_an_error(self) -> None:
        with self.assertRaises(GateError):
            self.load("")

    def test_only_related_checks_run(self) -> None:
        profile = self.load(CHECK.format(id="a", paths="a/**") + CHECK.format(id="b", paths="b/**"))
        chosen, unclaimed = profiles.select(profile, ["a/deep/file.py"])
        self.assertEqual(([c.id for c in chosen], unclaimed), (["a"], []))

    def test_a_path_nobody_claims_runs_everything(self) -> None:
        text = CHECK.format(id="all", paths="**") + CHECK.format(id="b", paths="b/**")
        chosen, unclaimed = profiles.select(self.load(text), ["new/thing.go"])
        self.assertEqual((len(chosen), unclaimed), (2, ["new/thing.go"]))

    def test_a_check_on_every_path_runs_even_when_no_file_changed(self) -> None:
        text = CHECK.format(id="all", paths="**") + CHECK.format(id="b", paths="b/**")
        chosen, _ = profiles.select(self.load(text), [])
        self.assertEqual([c.id for c in chosen], ["all"])

    def test_every_shipped_profile_loads(self) -> None:
        for path in (GATE / "profiles").glob("*.toml"):
            self.assertEqual(profiles.load(path).name, path.stem)


class TheCommands(unittest.TestCase):
    def run_one(self, run: str, **more: object) -> Result:
        check = profiles.Check("c", run, ["**"], "do this", **more)  # type: ignore[arg-type]
        with tempfile.TemporaryDirectory() as folder:
            env = commands.clean_env(Path(folder), {})
            return next(iter(commands.run_all([check], 1, Path(folder), env)))

    def test_a_failure_hidden_by_a_pipe_still_fails(self) -> None:
        self.assertEqual(self.run_one("false | cat").status, "fail")

    def test_a_missing_program_is_not_a_pass(self) -> None:
        result = self.run_one("true", needs=["no-such-program"])
        self.assertEqual((result.status, verdict([result])), ("error", "incomplete"))

    def test_a_check_that_hangs_is_stopped(self) -> None:
        self.assertEqual(self.run_one("sleep 30 & sleep 30", timeout=1).status, "error")

    def test_the_callers_secrets_do_not_reach_the_checks(self) -> None:
        import os

        os.environ["SOME_TOKEN"] = "x"
        self.addCleanup(os.environ.pop, "SOME_TOKEN")
        self.assertEqual(self.run_one('test -z "${SOME_TOKEN:-}"').status, "pass")


class TheVerdict(unittest.TestCase):
    def test_only_blocking_checks_decide(self) -> None:
        informs = Result("a", "fail", "", effect="inform")
        self.assertEqual(verdict([informs]), "pass")
        self.assertEqual(verdict([informs, Result("b", "error", "")]), "incomplete")
        self.assertEqual(verdict([Result("b", "error", ""), Result("c", "fail", "")]), "fail")

    def test_the_page_says_what_to_fix_and_what_was_not_checked(self) -> None:
        meta = {"repo": "r", "base": "b" * 40, "head": "h" * 40, "files": 1, "seconds": 1.0,
                "not_covered": ["the browser"]}  # fmt: skip
        page = as_markdown(as_json(meta, [Result("t", "fail", "bad", fix="do this", output="log")]))
        for text in ("# Gate: fail", "**To fix:** do this", "    log", "- the browser"):
            self.assertIn(text, page)


class TheMeasures(WithRepo):
    TESTS = ["tests/**"]
    RULES = profiles.Weakening(["**/pyproject.toml", ".github/**"])

    def test_scope(self) -> None:
        diff = self.diff({"src/a.py": "1", "tests/t.py": "1"}, {"src/a.py": "2", "tests/t.py": "2"})
        self.assertEqual(measures.scope(diff, ["src/**", "tests/**"], []).status, "pass")
        self.assertEqual(measures.scope(diff, ["src/**"], []).status, "fail")
        self.assertEqual(measures.scope(diff, [], ["tests/**"]).status, "fail")

    def test_ways_to_weaken_a_check(self) -> None:
        test = "def test_a():\n    assert f() == 1\n    assert g() == 2\n"
        settings = "[project]\ndependencies = []\n[tool.ruff]\nline-length = 90\n"
        base = {"tests/test_a.py": test, "pyproject.toml": settings, "a.py": "x = 1\n"}
        cases: dict[str, dict[str, str | None]] = {
            "1 test(s) removed": {"tests/test_a.py": "x = 1\n"},
            "assertion": {"tests/test_a.py": test.replace("    assert g() == 2\n", "")},
            "noqa": {"a.py": "x = 1  # noqa\n"},
            "skipped test": {"tests/test_a.py": "import pytest\n@pytest.mark.skip\n" + test},
            "check settings": {"pyproject.toml": settings.replace("90", "200")},
            "runs a check": {".github/ci.yml": "x"},
        }
        for expected, after in cases.items():
            with self.subTest(expected):
                result = measures.weakened(self.diff(base, after), self.TESTS, self.RULES)
                self.assertEqual(result.status, "flag")
                self.assertIn(expected, " ".join(result.details))
                self.commit({name: None for name in after if name not in base})

    def test_a_dependency_or_a_new_test_weakens_nothing(self) -> None:
        settings = "[project]\ndependencies = []\n[tool.ruff]\nline-length = 90\n"
        diff = self.diff(
            {"pyproject.toml": settings},
            {"pyproject.toml": settings.replace("[]", '["a"]'), "tests/t.py": "def test_b(): ..."},
        )
        self.assertEqual(measures.weakened(diff, self.TESTS, self.RULES).status, "pass")

    def test_a_test_moved_to_another_file_was_not_removed(self) -> None:
        test = "def test_a():\n    assert 1  # type: ignore\n"
        diff = self.diff({"tests/a.py": test, "tests/b.py": "x = 1\n"},
                         {"tests/a.py": "y = 1\n", "tests/b.py": test})  # fmt: skip
        self.assertEqual(measures.weakened(diff, self.TESTS, self.RULES).details, [])

    def test_a_test_file_is_not_untested_code(self) -> None:
        diff = self.diff({"a": "1"}, {"tests/t.py": "def test_b(): ...\n"})
        goal = profiles.Coverage(["**/*.py"], 80, 70)
        result, _ = measures.coverage(diff, goal, self.TESTS, self.tmp, self.repo, {})
        self.assertEqual((result.status, result.summary), ("pass", "no measured line changed"))

    def test_mutants_stay_on_the_changed_lines_and_parse(self) -> None:
        source = 'é = "é"; a = 1 < b\ndef f(x: int = 2) -> bool:\n    return x and not a\n'
        first = measures.mutants(source, {1})
        self.assertEqual({line for line, _, _ in first}, {1})
        self.assertIn("(1 <= b)", first[0][2] + first[1][2])
        for _, _, mutated in measures.mutants(source, {1, 2, 3}):
            compile(mutated, "m", "exec")

    def test_mutation_tells_a_real_test_from_an_empty_one(self) -> None:
        (self.repo / "m.py").write_text("def adult(age):\n    return age >= 18\n")
        env = commands.clean_env(self.tmp, {})
        rule = profiles.Mutation(["m.py"], "")
        weak = "import m; m.adult(18)"
        strong = "import m; assert m.adult(18) and m.adult(19) and not m.adult(17)"
        for body, status in ((weak, "flag"), (strong, "pass")):
            rule.run = f"python3 -c '{body}'"
            result = measures.mutation(rule, {"m.py": {2}}, self.repo, env)
            assert result is not None
            self.assertEqual(result.status, status, result.details)
        self.assertIn("age >= 18", (self.repo / "m.py").read_text())

        rule.run = "true"  # tests of something else
        result = measures.mutation(rule, {"m.py": {2}}, self.repo, env)
        assert result is not None
        self.assertEqual(result.status, "error")


if __name__ == "__main__":
    unittest.main()
