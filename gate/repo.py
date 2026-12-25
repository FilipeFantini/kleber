"""Git access: which commits are compared, what changed, and a disposable checkout.

The repository under test is only read. Checks run in a clone that shares its objects, so
nothing they write (environments, caches, build output) lands in the original.
"""

from __future__ import annotations

import re
import subprocess
from dataclasses import dataclass, field
from pathlib import Path

HUNK = re.compile(r"^@@ -\d+(?:,\d+)? \+(\d+)(?:,(\d+))? @@")


class GateError(Exception):
    """The gate cannot give a verdict. Never reported as a pass."""


def git(repo: Path, *args: str) -> str:
    done = subprocess.run(
        # --no-optional-locks: reading a repository someone is working in takes no lock there.
        ["git", "--no-optional-locks", "-C", str(repo), "-c", "core.quotePath=false", *args],
        capture_output=True,
        text=True,
        errors="replace",
    )
    if done.returncode != 0:
        raise GateError(f"git {' '.join(args[:3])} failed: {done.stderr.strip()}")
    return done.stdout


@dataclass
class Change:
    """One changed file. `old` is None when added, `new` is None when deleted."""

    old: str | None
    new: str | None

    @property
    def path(self) -> str:
        return self.new or self.old or ""


@dataclass
class Diff:
    repo: Path
    base: str
    head: str
    changes: list[Change] = field(default_factory=list)

    @classmethod
    def between(cls, repo: Path, base_ref: str, head_ref: str) -> Diff:
        head = git(repo, "rev-parse", "--verify", f"{head_ref}^{{commit}}").strip()
        target = git(repo, "rev-parse", "--verify", f"{base_ref}^{{commit}}").strip()
        base = git(repo, "merge-base", target, head).strip()
        diff = cls(repo, base, head)
        fields = git(repo, "diff", "--name-status", "-z", "-M", base, head).split("\0")
        i = 0
        while i < len(fields) - 1:
            status = fields[i][:1]
            if status in "RC":
                old = fields[i + 1] if status == "R" else None
                diff.changes.append(Change(old, fields[i + 2]))
                i += 3
                continue
            path = fields[i + 1]
            diff.changes.append(
                Change(None if status == "A" else path, None if status == "D" else path)
            )
            i += 2
        return diff

    @property
    def paths(self) -> list[str]:
        """Every path the change touches, the old name of a renamed file included."""
        return sorted({p for c in self.changes for p in (c.old, c.new) if p})

    def text(self, commit: str, path: str | None) -> str:
        """A file's content at a commit; empty when it does not exist there."""
        if path is None:
            return ""
        done = subprocess.run(
            ["git", "-C", str(self.repo), "show", f"{commit}:{path}"], capture_output=True
        )
        return done.stdout.decode("utf-8", "replace") if done.returncode == 0 else ""

    def changed_lines(self, change: Change) -> set[int]:
        """Line numbers, in the new file, that the change added or modified."""
        if change.new is None:
            return set()
        names = [p for p in (change.old, change.new) if p]
        out = git(self.repo, "diff", "-U0", "-M", "--no-color", "--no-ext-diff",
                  self.base, self.head, "--", *names)  # fmt: skip
        lines: set[int] = set()
        for line in out.splitlines():
            # With no context lines, content starts with + - or \, so @@ is always a header.
            if match := HUNK.match(line):
                start, count = int(match[1]), int(match[2] or 1)
                lines.update(range(start, start + count))
        return lines


def is_dirty(repo: Path) -> bool:
    return bool(git(repo, "status", "--porcelain").strip())


def checkout(repo: Path, commit: str, into: Path) -> None:
    common = git(repo, "rev-parse", "--path-format=absolute", "--git-common-dir").strip()
    done = subprocess.run(
        ["git", "clone", "--quiet", "--shared", "--no-checkout", common, str(into)],
        capture_output=True,
        text=True,
    )
    if done.returncode != 0:
        raise GateError(f"could not clone {repo}: {done.stderr.strip()}")
    git(into, "checkout", "--quiet", "--detach", commit)
