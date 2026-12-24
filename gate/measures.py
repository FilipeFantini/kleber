"""Measures the repository's own commands do not give: scope, weakened checks, complexity,
coverage of the changed lines, and mutation testing.

They read the change (base against head), so a repository is only held to what the change did.
"""

from __future__ import annotations

import ast
import json
import re
import time
import tomllib
from collections import Counter
from pathlib import Path

from commands import shell, tail
from profiles import Complexity, Coverage, Mutation, Weakening, matches
from repo import Change, Diff
from results import Result

RUFF = "ruff==0.14.10"
COVERAGE = "coverage==7.13.0"

SUPPRESSIONS = {
    "noqa": re.compile(r"#\s*noqa|--\s*noqa"),
    "type: ignore": re.compile(r"#\s*type:\s*ignore"),
    "no cover": re.compile(r"#\s*pragma:\s*no cover"),
    "nosec": re.compile(r"#\s*nosec"),
    "skipped test": re.compile(r"pytest\.(?:mark\.)?(?:skip|skipif|xfail|importorskip)\b"),
}
# The parts of a pyproject.toml that decide what a check accepts. Dependencies are not here.
CHECK_TABLES = ("ruff", "mypy", "pytest", "coverage", "sqlfluff")


# ---------- scope ----------
def scope(diff: Diff, allowed: list[str], protected: list[str]) -> Result:
    """The task's limits: only `allowed` paths change, and `protected` ones never do.

    The acceptance tests the architect wrote go in `protected`.
    """
    outside = [p for p in diff.paths if allowed and not matches(p, allowed)]
    touched = [p for p in diff.paths if matches(p, protected)]
    details = [f"{p}: outside the task's scope" for p in outside]
    details += [f"{p}: protected, the task may not change it" for p in touched]
    if not details:
        return Result("scope", "pass", "every changed file is within the task")
    return Result(
        "scope", "fail", f"{len(details)} file(s) the task may not change", details=details,
        fix="Restore these files to the base commit. If the task needs them, stop and report it.",
    )  # fmt: skip


# ---------- weakened checks ----------
def _tests(source: str) -> dict[str, int]:
    """Each test function in a file and how many assertions it makes."""
    try:
        tree = ast.parse(source)
    except SyntaxError:
        return {}
    found: dict[str, int] = {}
    for node in ast.walk(tree):
        if isinstance(node, ast.FunctionDef | ast.AsyncFunctionDef) and node.name.startswith(
            "test"
        ):
            raises = ("raises", "warns", "fail")
            found[node.name] = sum(
                isinstance(n, ast.Assert) or (isinstance(n, ast.Attribute) and n.attr in raises)
                for n in ast.walk(node)
            )
    return found


def _check_tables(source: str) -> dict[str, object]:
    tool = tomllib.loads(source).get("tool", {}) if source else {}
    return {name: tool[name] for name in CHECK_TABLES if name in tool}


def weakened(diff: Diff, tests: list[str], rules: Weakening) -> Result:
    """Edits that can turn a red check green without fixing the code. They need a human reason."""
    details: list[str] = []
    before: dict[str, dict[str, int]] = {}  # file -> test -> assertions
    after: dict[str, dict[str, int]] = {}
    added: Counter[str] = Counter()
    for change in diff.changes:
        old, new = diff.text(diff.base, change.old), diff.text(diff.head, change.new)
        is_test = any(p and matches(p, tests) for p in (change.old, change.new))
        if matches(change.path, rules.config):
            if not change.path.endswith("pyproject.toml"):
                details.append(f"{change.path}: configures or runs a check")
            elif _check_tables(old) != _check_tables(new):
                details.append(f"{change.path}: check settings changed under [tool]")
        if is_test and change.path.endswith(".py"):
            before[change.path], after[change.path] = _tests(old), _tests(new)
        elif is_test and change.new is None:
            details.append(f"{change.path}: test file deleted")
        if not change.path.endswith(".md"):
            for name, pattern in SUPPRESSIONS.items():
                # An untyped fixture in a test hides nothing about the product's types.
                if not (is_test and name == "type: ignore"):
                    added[name] += len(pattern.findall(new)) - len(pattern.findall(old))
    # A test that moved to another changed file was not removed.
    kept = {name for found in after.values() for name in found}
    for path, found in sorted(before.items()):
        if gone := [name for name in found if name not in kept]:
            details.append(f"{path}: {len(gone)} test(s) removed or renamed: {', '.join(gone)}")
        for name, count in found.items():
            if (now := after[path].get(name, count)) < count:
                details.append(f"{path} {name}: {count} assertion(s) before, {now} now")
    details += [f"{count} more `{name}`" for name, count in added.items() if count > 0]
    if not details:
        return Result("weakened-checks", "pass", "no test, setting or suppression was loosened")
    return Result(
        "weakened-checks", "flag", f"{len(details)} edit(s) that could hide a failure",
        effect="inform", details=details,
        fix="Undo the edit, or give the reviewer the reason for each one.",
    )  # fmt: skip


# ---------- complexity ----------
def _complexities(root: Path, env: dict[str, str]) -> dict[str, dict[str, int]]:
    """File -> function -> cyclomatic complexity, for functions above 1."""
    script = (
        f"uvx --from '{RUFF}' ruff check --isolated --no-cache --exit-zero --select C901 "
        "--config 'lint.mccabe.max-complexity=1' --output-format json ."
    )
    code, output = shell(script, root, env, 120)
    start = output.find("[")
    if code != 0 or start < 0:
        raise RuntimeError(tail(output))
    found: dict[str, dict[str, int]] = {}
    for item in json.JSONDecoder().raw_decode(output[start:])[0]:
        if match := re.match(r"`(.+?)` is too complex \((\d+) >", item["message"]):
            path = str(Path(item["filename"]).relative_to(root.resolve()))
            functions = found.setdefault(path, {})
            functions[match[1]] = max(int(match[2]), functions.get(match[1], 0))
    return found


def _product(diff: Diff, files: list[str], tests: list[str]) -> list[Change]:
    """The changed files a measure is about: test code is never measured as product code."""
    return [
        c for c in diff.changes if c.new and matches(c.new, files) and not matches(c.new, tests)
    ]


def complexity(
    diff: Diff, limits: Complexity, tests: list[str], scratch: Path, env: dict[str, str]
) -> Result:
    changes = _product(diff, limits.files, tests)
    result = Result("complexity", "pass", "no function crossed the limit", effect="inform")
    if not changes:
        result.summary = "no measured file changed"
        return result
    trees = {"base": scratch / "base", "head": scratch / "head"}
    for change in changes:
        for side, commit, name in (
            ("base", diff.base, change.old),
            ("head", diff.head, change.new),
        ):
            # Both sides under the new name, so a renamed file compares with itself.
            target = trees[side] / str(change.new)
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(diff.text(commit, name))
    try:
        base, head = (_complexities(trees[side], env) for side in ("base", "head"))
    except RuntimeError as error:
        return Result("complexity", "error", "ruff did not run", effect="inform", output=str(error))
    worst = 0
    for path, functions in sorted(head.items()):
        for name, now in functions.items():
            was = base.get(path, {}).get(name, 0)
            if now <= was:
                continue
            worst = max(worst, now)
            if now > limits.review:
                limit = "justify or refactor" if now > limits.justify else "review"
                result.details.append(f"{path} `{name}`: {was or 'new'} -> {now} ({limit})")
    result.metrics["worst_worsened"] = worst
    if result.details:
        result.status = "flag"
        result.summary = f"{len(result.details)} function(s) became harder to follow"
        result.fix = "Split the function, or tell the reviewer why it stays whole."
    return result


# ---------- coverage of the changed lines ----------
def _statements(source: str) -> set[int]:
    """Lines that hold a statement, for a file no test imported."""
    return {n.lineno for n in ast.walk(ast.parse(source)) if isinstance(n, ast.stmt)}


def _ranges(lines: set[int]) -> str:
    out: list[str] = []
    ordered = sorted(lines)
    start = 0
    for i, line in enumerate(ordered):
        if i + 1 == len(ordered) or ordered[i + 1] != line + 1:
            first = ordered[start]
            out.append(str(first) if first == line else f"{first}-{line}")
            start = i + 1
    return ", ".join(out)


def coverage(
    diff: Diff, goal: Coverage, tests: list[str], data: Path, cwd: Path, env: dict[str, str]
) -> tuple[Result, dict[str, set[int]]]:
    """Share of the changed lines and branches that a test ran, and the lines that ran."""
    result = Result("changed-coverage", "pass", "", effect="inform")
    measured = {
        c.path: lines for c in _product(diff, goal.files, tests) if (lines := diff.changed_lines(c))
    }
    if not measured:
        result.summary = "no measured line changed"
        return result, {}
    parts = " ".join(f"'{p}'" for p in sorted(data.glob(".coverage*")))
    if not parts:
        result.status, result.summary = "error", "no test run left coverage data"
        return result, {}
    report = data / "coverage.json"
    tool = f"uv run --no-project --with '{COVERAGE}' coverage"
    code, output = shell(
        f"{tool} combine -q --data-file='{data}/all' {parts} && "
        f"{tool} json -q --ignore-errors --data-file='{data}/all' -o '{report}'",
        cwd, env, 300,
    )  # fmt: skip
    if code != 0:
        result.status, result.summary, result.output = "error", "coverage failed", tail(output)
        return result, {}
    files = json.loads(report.read_text())["files"]
    ran: dict[str, set[int]] = {}
    total = hit = branches = taken = 0
    for path, lines in sorted(measured.items()):
        seen = files.get(path)
        if seen:
            executed, missing = set(seen["executed_lines"]), set(seen["missing_lines"])
            went = [b for b in seen["executed_branches"] if b[0] in lines]
            not_taken = [b for b in seen["missing_branches"] if b[0] in lines]
            taken += len(went)
            branches += len(went) + len(not_taken)
        else:
            executed, missing = set(), _statements(diff.text(diff.head, path))
        ran[path] = lines & executed
        total += len(lines & (executed | missing))
        hit += len(ran[path])
        if untested := lines & missing:
            result.details.append(f"{path}: no test runs line(s) {_ranges(untested)}")
    if not total:
        result.summary = "the change holds no executable line"
        return result, ran
    share = 100 * hit / total
    branch_share = 100 * taken / branches if branches else 100.0
    result.metrics = {"lines": round(share, 1), "branches": round(branch_share, 1),
                      "lines_total": total, "branches_total": branches}  # fmt: skip
    result.summary = f"{share:.0f}% of {total} changed line(s), "
    result.summary += f"{branch_share:.0f}% of {branches} branch(es)" if branches else "no branch"
    if share < goal.lines or branch_share < goal.branches:
        result.status = "flag"
        result.summary += f"; the goal is {goal.lines}% and {goal.branches}%"
        result.fix = "Add tests that run these lines and assert what they produce."
    return result, ran


# ---------- mutation ----------
SWAPS: dict[type, type] = {
    ast.Lt: ast.LtE, ast.LtE: ast.Lt, ast.Gt: ast.GtE, ast.GtE: ast.Gt, ast.Eq: ast.NotEq,
    ast.NotEq: ast.Eq, ast.Is: ast.IsNot, ast.IsNot: ast.Is, ast.In: ast.NotIn, ast.NotIn: ast.In,
    ast.Add: ast.Sub, ast.Sub: ast.Add, ast.Mult: ast.Div, ast.Div: ast.Mult,
    ast.And: ast.Or, ast.Or: ast.And,
}  # fmt: skip


def _mutate(node: ast.AST) -> ast.expr | None:
    """The same expression with one small error, or None when there is nothing to change."""
    if isinstance(node, ast.Compare) and type(node.ops[0]) in SWAPS:
        ops = [SWAPS[type(node.ops[0])](), *node.ops[1:]]
        return ast.Compare(node.left, ops, node.comparators)
    if isinstance(node, ast.BinOp) and type(node.op) in SWAPS:
        return ast.BinOp(node.left, SWAPS[type(node.op)](), node.right)
    if isinstance(node, ast.BoolOp):
        return ast.BoolOp(SWAPS[type(node.op)](), node.values)
    if isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.Not):
        return node.operand
    if isinstance(node, ast.Constant) and isinstance(node.value, bool):
        return ast.Constant(not node.value)
    if isinstance(node, ast.Constant) and isinstance(node.value, int | float):
        return ast.Constant(node.value + 1)
    return None


def mutants(source: str, lines: set[int]) -> list[tuple[int, str, str]]:
    """(line, description, mutated source) for each small error that fits in `lines`."""
    tree = ast.parse(source)
    raw = source.encode()
    starts = [0]
    for row in raw.splitlines(keepends=True):
        starts.append(starts[-1] + len(row))
    skipped: set[int] = set()
    for node in ast.walk(tree):
        # Annotations do not run; the inside of an f-string has no position of its own to edit.
        hidden = [getattr(node, "annotation", None), getattr(node, "returns", None)]
        hidden += [node] if isinstance(node, ast.JoinedStr) else []
        skipped.update(id(n) for h in hidden if h is not None for n in ast.walk(h))
    found = []
    for node in ast.walk(tree):
        if id(node) in skipped or not isinstance(node, ast.expr) or node.lineno not in lines:
            continue
        if (mutated := _mutate(node)) is None or node.end_lineno is None:
            continue
        begin = starts[node.lineno - 1] + node.col_offset
        end = starts[node.end_lineno - 1] + (node.end_col_offset or 0)
        text = ast.unparse(mutated)
        new = raw[:begin] + f"({text})".encode() + raw[end:]
        was = " ".join(raw[begin:end].decode().split())
        found.append((node.lineno, f"`{was[:70]}` -> `{text[:70]}`", new.decode()))
    return sorted(found)


def _spread[T](items: list[T], limit: int) -> list[T]:
    """At most `limit` items, evenly spaced: the same sample on every run."""
    if len(items) <= limit:
        return items
    return [items[i * len(items) // limit] for i in range(limit)]


def _survives(
    rule: Mutation, target: Path, source: str, cwd: Path, env: dict[str, str], limit: float
) -> bool:
    """Whether the tests still pass with `source` in place of the file."""
    original = target.read_bytes()
    try:
        target.write_text(source)
        code, _ = shell(rule.run, cwd, env, limit)
    finally:
        target.write_bytes(original)
    return code == 0


def mutation(
    rule: Mutation, ran: dict[str, set[int]], cwd: Path, env: dict[str, str]
) -> Result | None:
    """Plants small errors in the changed lines and counts those no test notices.

    Only lines a test runs are mutated: an error in an untested line is already reported.
    """
    result = Result("mutation", "pass", "", effect="inform")
    candidates = [
        (path, *mutant)
        for path, lines in sorted(ran.items())
        if lines and matches(path, rule.files)
        for mutant in mutants((cwd / path).read_text(), lines)
    ]
    if not candidates:
        return None
    # Two mutants of one size within a second would share a stale .pyc.
    env = {**env, "PYTHONDONTWRITEBYTECODE": "1"}
    start = time.monotonic()
    for cached in cwd.rglob("__pycache__/*.pyc"):
        if ".venv" not in cached.parts:
            cached.unlink()
    code, output = shell(rule.run, cwd, env, rule.budget_seconds)
    if code != 0:
        result.status, result.output = "error", tail(output)
        result.summary = "the tests do not pass before any error is planted"
        return result
    limit = max(10.0, 3 * (time.monotonic() - start))
    # A file these tests never load would look like one whose errors nobody notices.
    for path in sorted({c[0] for c in candidates}):
        if _survives(rule, cwd / path, "raise RuntimeError\n", cwd, env, limit):
            result.status = "error"
            result.summary = f"the profile's mutation tests do not load {path}"
            result.fix = "Point the profile's [[mutation]] `run` to the tests of this file."
            return result
    killed = survived = 0
    for path, line, description, source in _spread(candidates, rule.max_mutants):
        if time.monotonic() - start > rule.budget_seconds:
            break
        if _survives(rule, cwd / path, source, cwd, env, limit):
            survived += 1
            result.details.append(f"{path}:{line}: no test fails with {description}")
        else:
            killed += 1
    result.seconds = round(time.monotonic() - start, 1)
    tried = killed + survived
    result.metrics = {"planted": tried, "caught": killed, "possible": len(candidates)}
    result.summary = (
        f"tests caught {killed} of {tried} planted error(s), {len(candidates)} possible"
    )
    if survived:
        result.status = "flag"
        result.fix = "Assert the exact value at the boundary. An equivalent change can be ignored."
    return result
