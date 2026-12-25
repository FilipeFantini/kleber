"""A repository's profile: which commands check it, and which paths trigger them.

An unknown key is an error: a misspelt `paths` or `effect` would otherwise turn a check off
without anyone noticing.
"""

from __future__ import annotations

import hashlib
import re
import tomllib
from dataclasses import dataclass, field, fields
from functools import cache
from glob import translate
from pathlib import Path
from typing import Any

from repo import GateError


@cache
def _pattern(glob: str) -> re.Pattern[str]:
    return re.compile(translate(glob, recursive=True, include_hidden=True))


def matches(path: str, globs: list[str]) -> bool:
    return any(_pattern(g).match(path) for g in globs)


@dataclass
class Check:
    id: str
    run: str
    paths: list[str]
    fix: str
    effect: str = "block"  # block: a failure fails the gate; inform: it is only reported
    needs: list[str] = field(default_factory=list)  # programs that must be on PATH
    env: dict[str, str] = field(default_factory=dict)
    timeout: int = 900


@dataclass
class Coverage:
    files: list[str]
    lines: int
    branches: int


@dataclass
class Complexity:
    files: list[str]
    review: int
    justify: int


@dataclass
class Mutation:
    files: list[str]
    run: str
    max_mutants: int = 20
    budget_seconds: int = 600


@dataclass
class Weakening:
    config: list[str]


@dataclass
class Mirrors:
    path: str
    sha256: str


@dataclass
class Profile:
    name: str
    base: str
    not_covered: list[str]
    tests: list[str]  # test code: watched for removals, never measured as product code
    checks: list[Check]
    env: dict[str, str] = field(default_factory=dict)
    weakening: Weakening | None = None
    coverage: Coverage | None = None
    complexity: Complexity | None = None
    mutation: list[Mutation] = field(default_factory=list)
    mirrors: Mirrors | None = None
    sha256: str = ""


def _build(kind: type, table: dict[str, Any], where: str) -> Any:
    known = {f.name for f in fields(kind)} - {"sha256"} | ({"sha256"} if kind is Mirrors else set())
    if unknown := set(table) - known:
        raise GateError(f"{where}: unknown key(s) {', '.join(sorted(unknown))}")
    try:
        return kind(**table)
    except TypeError as error:
        raise GateError(f"{where}: {error}") from error


def load(path: Path) -> Profile:
    try:
        raw = path.read_bytes()
        table = tomllib.loads(raw.decode())
    except (OSError, tomllib.TOMLDecodeError) as error:
        raise GateError(f"profile {path}: {error}") from error
    table["checks"] = [
        _build(Check, c, f"check {c.get('id', '?')}") for c in table.pop("check", [])
    ]
    table["mutation"] = [_build(Mutation, m, "mutation") for m in table.pop("mutation", [])]
    for key, kind in {
        "weakening": Weakening,
        "coverage": Coverage,
        "complexity": Complexity,
        "mirrors": Mirrors,
    }.items():
        if key in table:
            table[key] = _build(kind, table[key], key)
    profile: Profile = _build(Profile, table, "profile")
    ids = [c.id for c in profile.checks]
    if not ids or len(ids) != len(set(ids)):
        raise GateError("profile: it needs checks, each with its own id")
    for check in profile.checks:
        if check.effect not in ("block", "inform"):
            raise GateError(f"check {check.id}: effect must be block or inform")
    profile.sha256 = hashlib.sha256(raw).hexdigest()
    return profile


def select(profile: Profile, paths: list[str]) -> tuple[list[Check], list[str]]:
    """The checks a change needs, and the paths no check claims.

    A path nothing claims runs every check: the profile does not know what it affects.
    """
    # A check on every path (a secret scan) always runs, and claims no file as its own.
    specific = [c for c in profile.checks if c.paths != ["**"]]
    unclaimed = [p for p in paths if not any(matches(p, c.paths) for c in specific)]
    known_harmless = ["**/*.md", "LICENSE"]
    unclaimed = [p for p in unclaimed if not matches(p, known_harmless)]
    if unclaimed:
        return list(profile.checks), unclaimed
    return [
        c for c in profile.checks if c not in specific or any(matches(p, c.paths) for p in paths)
    ], []
