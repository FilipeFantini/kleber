"""What happened to each merged pull request: which ones a later fix had to correct.

Read from git and GitHub, with no model. Git history says which lines a fix replaced, and those
lines belong to an earlier pull request. A fix that names it ("Introduced in #58") wins.
"""

from __future__ import annotations

import json
import math
import re
import subprocess
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from pathlib import Path
from statistics import median
from typing import Any

from repo import GateError, git

HORIZON = 14  # days a pull request has to prove itself; the same for all, so weeks compare
FIX = re.compile(r"^(fix|hotfix|bugfix|revert)\b", re.I)
DECLARED = re.compile(r"introduced\s+(?:in|by)\W*?(?:pull request |PR )?#(\d+)", re.I)
# Product: what can break something. Prose, tests and generated locks are left out.
PROSE = re.compile(r"\.(md|mdx|rst|txt|lock|svg|png|jpe?g|gif|pdf)$|(^|/)(LICENSE|NOTICE)$")
ASIDE = re.compile(r"(^|/)(docs?|tests?|__tests__)/|(^|/)test_[^/]+$|[._](test|spec)\.[a-z]+$")
LOCKS = re.compile(r"(^|/)(package-lock\.json|pnpm-lock\.yaml|go\.sum)$")
HUNK = re.compile(r"^@@ -(\d+)(?:,(\d+))? ")


def product(path: str) -> bool:
    return not (PROSE.search(path) or ASIDE.search(path) or LOCKS.search(path))


@dataclass
class Pull:
    number: int
    title: str
    url: str
    merged: datetime
    commit: str
    head: str
    fix: bool
    declared: int | None
    files: list[str] = field(default_factory=list)  # product files only
    first_ci: str = "unknown"  # pass | fail | unknown
    gate: dict[str, Any] | None = None
    fixed_by: list[int] = field(default_factory=list)
    days_to_fix: float | None = None

    def state(self, now: datetime) -> str:
        if self.days_to_fix is not None:
            return "fixed"
        return "young" if now - self.merged < timedelta(days=HORIZON) else "clean"


@dataclass
class Fix:
    pull: int
    source: int | None
    how: str  # declared | traced | unknown


def wilson(k: int, n: int, z: float = 1.96) -> tuple[float, float]:
    """The range the real rate is likely in; wide when there are few cases.

    Ported from Big Agentic Brain (evals/lib/stats.mjs, Apache-2.0).
    """
    if n == 0:
        return 0.0, 1.0
    p, d = k / n, 1 + z * z / n
    centre = (p + z * z / (2 * n)) / d
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return max(0.0, centre - half), min(1.0, centre + half)


# ---------- GitHub ----------
def gh(repo: Path, *args: str) -> Any:
    done = subprocess.run(["gh", *args], cwd=repo, capture_output=True, text=True)
    if done.returncode != 0:
        raise GateError(f"gh {' '.join(args[:2])} failed: {done.stderr.strip()}")
    return json.loads(done.stdout)


def when(text: str) -> datetime:
    return datetime.fromisoformat(text)


def pulls(rows: list[dict[str, Any]]) -> dict[int, Pull]:
    found = {}
    for row in rows:
        labels = {label["name"] for label in row["labels"]}
        fix = bool(FIX.search(row["title"])) or "bug" in labels
        declared = DECLARED.search(row["body"] or "") if fix else None
        found[row["number"]] = Pull(
            row["number"], row["title"], row["url"], when(row["mergedAt"]),
            row["mergeCommit"]["oid"], row["headRefOid"], fix,
            int(declared[1]) if declared else None,
        )  # fmt: skip
    return found


def first_ci(rows: list[dict[str, Any]], runs: list[dict[str, Any]]) -> dict[int, str]:
    """The first commit CI saw in each pull request. A run repeated by hand counts as failed."""
    by_branch: dict[str, list[dict[str, Any]]] = {}
    for run in runs:
        by_branch.setdefault(run["headBranch"], []).append(run)
    result = {}
    for row in rows:
        opened, merged = when(row["createdAt"]) - timedelta(minutes=2), when(row["mergedAt"])
        mine = [r for r in by_branch.get(row["headRefName"], [])
                if opened <= when(r["createdAt"]) <= merged]  # fmt: skip
        if not mine:
            continue
        sha = min(mine, key=lambda r: r["createdAt"])["headSha"]
        first = [r for r in mine if r["headSha"] == sha]
        bad = any(r["conclusion"] in ("failure", "timed_out") or r["attempt"] > 1 for r in first)
        result[row["number"]] = "fail" if bad else "pass"
    return result


# ---------- git ----------
def owners(repo: Path, found: dict[int, Pull]) -> dict[str, int]:
    """Commit -> pull request, for squashed and merged ones."""

    def one(p: Pull) -> list[tuple[str, int]]:
        listed = git(repo, "rev-list", f"{p.commit}^1..{p.commit}")
        return [(sha, p.number) for sha in listed.split()]

    with ThreadPoolExecutor(4) as pool:
        return dict(pair for pairs in pool.map(one, found.values()) for pair in pairs)


def replaced(repo: Path, commit: str) -> list[tuple[str, int, int]]:
    """The product lines a commit removed or rewrote: file, first line, how many."""
    ranges, name = [], ""
    for line in git(repo, "diff", "-U0", "-M", f"{commit}^1", commit).splitlines():
        if line.startswith("--- "):
            name = line[6:].rstrip("\t") if line.startswith("--- a/") else ""
        elif (m := HUNK.match(line)) and name and product(name) and m[2] != "0":
            ranges.append((name, int(m[1]), int(m[2] or 1)))
    return ranges


def trace(repo: Path, pull: Pull, owner: dict[str, int], known: dict[int, Pull]) -> Fix:
    if pull.declared in known and pull.declared != pull.number:
        return Fix(pull.number, pull.declared, "declared")
    votes: Counter[int | None] = Counter()
    for name, first, count in replaced(repo, pull.commit):
        blame = git(repo, "blame", "-l", "-s", "-w", f"-L{first},+{count}",
                    f"{pull.commit}^1", "--", name)  # fmt: skip
        votes.update(owner.get(b.split()[0].lstrip("^")) for b in blame.splitlines())
    if votes:
        source, lines = votes.most_common(1)[0]
        if source is not None and lines * 2 >= votes.total():
            return Fix(pull.number, source, "traced")
    return Fix(pull.number, None, "unknown")


# ---------- the report's data ----------
def gate_runs(log: Path, name: str) -> dict[str, dict[str, Any]]:
    """The last gate run of each commit, by commit."""
    if not log.is_file():
        return {}
    events = [json.loads(line) for line in log.read_text().splitlines()]
    return {e["head"]: e for e in sorted(events, key=lambda e: e["at"]) if e["repo"] == name}


def link(found: dict[int, Pull], fixes: list[Fix]) -> None:
    """Record on each pull request the fixes that corrected it."""
    for fix in fixes:
        if fix.source is None:
            continue
        source, days = found[fix.source], found[fix.pull].merged - found[fix.source].merged
        source.fixed_by.append(fix.pull)
        after = max(0.0, days.total_seconds() / 86400)
        earlier = source.days_to_fix
        source.days_to_fix = after if earlier is None else min(after, earlier)


def collect(repo: Path, log: Path, name: str, limit: int = 1000) -> tuple[list[Pull], list[Fix]]:
    fields = "number,title,body,url,createdAt,mergedAt,mergeCommit,headRefName,headRefOid,labels"
    calls = [
        ("pr", "list", "--state", "merged", "--limit", str(limit), "--json", fields),
        ("run", "list", "--event", "pull_request", "--limit", str(limit), "--json",
         "conclusion,headBranch,headSha,createdAt,attempt"),
    ]  # fmt: skip
    with ThreadPoolExecutor(4) as pool:
        rows, runs = pool.map(lambda c: gh(repo, *c), calls)
        # A commit the clone does not have (another base branch, no fetch) cannot be read.
        here = set(git(repo, "rev-list", "--all").split())
        rows = [r for r in rows if (r["mergeCommit"] or {}).get("oid") in here]
        found = pulls(rows)
        ci, gates = first_ci(rows, runs), gate_runs(log, name)

        def files(p: Pull) -> list[str]:
            listed = git(repo, "diff", "--name-only", "-z", f"{p.commit}^1", p.commit)
            return [f for f in listed.split("\0") if f and product(f)]

        for p, touched in zip(found.values(), pool.map(files, found.values()), strict=True):
            p.files, p.first_ci = touched, ci.get(p.number, "unknown")
            p.gate = gates.get(p.commit) or gates.get(p.head)
        owner = owners(repo, found)
        fixing = [p for p in found.values() if p.fix]
        fixes = list(pool.map(lambda p: trace(repo, p, owner, found), fixing))
    link(found, fixes)
    return sorted(found.values(), key=lambda p: p.merged, reverse=True), fixes


def area(path: str) -> str:
    folders = path.split("/")[:-1]
    return "/".join(folders[:3]) or "(root)"


def summary(all_pulls: list[Pull], fixes: list[Fix], now: datetime, days: int) -> dict[str, Any]:
    """The numbers of the page, over the pull requests merged in the last `days`."""
    since = now - timedelta(days=days)
    recent = [p for p in all_pulls if p.merged >= since]
    changes = [p for p in recent if p.files]
    judged = [p for p in changes if now - p.merged >= timedelta(days=HORIZON)]
    escaped = [p for p in judged if p.days_to_fix is not None and p.days_to_fix <= HORIZON]
    low, high = wilson(len(escaped), len(judged))
    times = [p.days_to_fix for p in changes if p.days_to_fix is not None]
    with_ci = [p for p in recent if p.first_ci != "unknown"]
    in_window = {p.number: p for p in recent if p.fix}
    mine = [f for f in fixes if f.pull in in_window]
    weeks: dict[str, Counter[str]] = {}
    for p in sorted(changes, key=lambda p: p.merged):
        monday = (p.merged - timedelta(days=p.merged.weekday())).date().isoformat()
        weeks.setdefault(monday, Counter())[p.state(now)] += 1
    areas = Counter(a for f in mine for a in {area(x) for x in in_window[f.pull].files})
    return {
        "days": days, "horizon": HORIZON, "generated": now.isoformat(timespec="seconds"),
        "pulls": len(recent), "changes": len(changes),
        "judged": len(judged), "escaped": len(escaped), "escaped_range": [low, high],
        "days_to_fix": median(times) if times else None, "days_to_fix_of": len(times),
        "ci_first": sum(p.first_ci == "pass" for p in with_ci), "ci_known": len(with_ci),
        "gated": sum(p.gate is not None for p in changes),
        "fixes": dict(Counter(f.how for f in mine)),
        "weeks": {k: dict(v) for k, v in weeks.items()}, "areas": areas.most_common(8),
    }  # fmt: skip
