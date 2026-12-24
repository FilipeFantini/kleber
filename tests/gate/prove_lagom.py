"""Plants known defects in throwaway clones of Lagom and checks that the gate names each one.

    uv run --no-project --python 3.13 python tests/gate/prove_lagom.py ~/Git/lagom [case ...]

A gate that never fails proves nothing. Each case runs only the check meant to catch it, so this
measures detection; false alarms are measured on real merged changes (docs/results). Lagom itself
is only read. Exits 1 if a defect goes unnoticed.
"""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import tempfile
import time
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
BASE = "origin/main"


@dataclass
class Case:
    name: str
    expect: str  # the check that must notice
    status: str  # fail (blocks) or flag (the reviewer is told)
    steps: list[Callable[[Path], None]]  # one commit each
    options: list[str] = field(default_factory=list)


def swap(path: str, old: str, new: str) -> Callable[[Path], None]:
    def edit(repo: Path) -> None:
        text = (repo / path).read_text()
        if text.count(old) != 1:
            raise SystemExit(f"{path}: expected one {old!r}, found {text.count(old)}")
        (repo / path).write_text(text.replace(old, new))

    return edit


def append(path: str, text: str) -> Callable[[Path], None]:
    def edit(repo: Path) -> None:
        with (repo / path).open("a") as file:
            file.write(text)

    return edit


def leak(repo: Path) -> None:
    # Shaped like a GitHub token and built here, so that this file holds none.
    token = "gh" + "p_" + "".join(chr(97 + (i * 7) % 26) + str(i % 10) for i in range(18))
    append("tools/pin_image.py", f'\nTOKEN = "{token}"\n')(repo)


def unleak(repo: Path) -> None:
    text = (repo / "tools/pin_image.py").read_text()
    (repo / "tools/pin_image.py").write_text(text[: text.index("\nTOKEN")])


PIN, PIN_TEST = "tools/pin_image.py", "tools/tests/test_pin_image.py"
RULES = "data/orchestration/lagom_orchestration/endurance/rules.py"
SILVER = "data/warehouse/models/staging/usgs/stg_usgs__events.sql"
TANGLED = "\n\ndef tangled(n: int) -> int:\n" + "".join(
    f"    if n == {i}:\n        return {i * i}\n" for i in range(16)
) + "    return 0\n"  # fmt: skip

CASES = [
    Case("logic error in a tool", "tools-tests", "fail",
         [swap(PIN, "if len(matches) != 1:", "if len(matches) < 1:")]),
    Case("inverted comparison in the rule engine", "orchestration-tests", "fail",
         [swap(RULES, "else rule.limit < other.limit", "else rule.limit > other.limit")]),
    Case("wrong return type", "tools-types", "fail",
         [swap(PIN, "def current(text: str) -> str:", "def current(text: str) -> int:")]),
    Case("silver keeps every revision (duplicate events)", "dbt-build", "fail",
         [swap(SILVER, "where revision_rank = 1", "where revision_rank >= 1")]),
    Case("silver drops weak earthquakes in silence", "dbt-build", "fail",
         [swap(SILVER, "where revision_rank = 1",
               "where revision_rank = 1 and properties__mag > 3")]),
    Case("secret committed", "secrets", "fail", [leak]),
    Case("secret committed, then removed", "secrets", "fail", [leak, unleak]),
    Case("link to a file that does not exist", "doc-links", "fail",
         [append("README.md", "\n[x](docs/no-such-page.md)\n")]),
    Case("container without a memory limit", "resource-budget", "fail",
         [swap("infra/argocd/values.yaml", "    limits: {memory: 640Mi}\n", "")]),
    Case("file outside the task", "scope", "fail",
         [append("README.md", "\nx\n")], ["--allow", "tools/**"]),
    Case("acceptance test edited", "scope", "fail",
         [append(PIN_TEST, "\n# x\n")], ["--protect", PIN_TEST]),
    Case("test removed", "weakened-checks", "flag",
         [swap(PIN_TEST, "def test_pin_changes_only_the_tag", "def pin_changes_only_the_tag")]),
    Case("type error silenced", "weakened-checks", "flag",
         [swap(PIN, "def current(text: str) -> str:",
               "def current(text: str) -> int:  # type: ignore")]),
    Case("lint rule dropped", "weakened-checks", "flag",
         [swap("tools/pyproject.toml", '"B", "UP"]', '"UP"]')]),
    Case("tangled function", "complexity", "flag", [append(PIN, TANGLED)]),
    Case("code no test runs", "changed-coverage", "flag", [append(PIN, TANGLED)]),
]  # fmt: skip


def prove(case: Case, lagom: Path) -> dict[str, object]:
    with tempfile.TemporaryDirectory() as folder:
        repo = Path(folder) / "lagom"

        def git(*args: str) -> None:
            identity = ["-c", "user.name=proof", "-c", "user.email=proof@example.com"]
            subprocess.run(["git", "-C", str(repo), *identity, *args], check=True,
                           capture_output=True)  # fmt: skip

        rev_parse = ["git", "--no-optional-locks", "-C", str(lagom), "rev-parse", BASE]
        base = subprocess.run(rev_parse, check=True, capture_output=True, text=True).stdout.strip()
        subprocess.run(["git", "clone", "-q", "--shared", "--no-checkout", str(lagom), str(repo)],
                       check=True)  # fmt: skip
        git("checkout", "-q", "--detach", base)
        for step in case.steps:
            step(repo)
            git("commit", "-q", "-a", "-m", "proof")
        # The profile without the checks this case is not about. The measures always run.
        wanted = {"changed-coverage": "tools-tests"}.get(case.expect, case.expect)
        head, *blocks = re.split(r"(?m)^(?=\[\[)", (ROOT / "gate/profiles/lagom.toml").read_text())
        kept = [b for b in blocks if f'id = "{wanted}"' in b] or [
            b for b in blocks if 'id = "whitespace"' in b
        ]
        profile = Path(folder) / "lagom.toml"
        profile.write_text(head + "".join(kept))
        # A home of its own: planted defects do not enter the log of real runs.
        home = Path(folder) / "llm"
        (home / "gate").mkdir(parents=True)
        real = Path(os.environ.get("LLM_HOME", Path.home() / ".local-llm"))
        (home / "gate/bin").symlink_to(real / "gate/bin")
        start = time.monotonic()
        done = subprocess.run(
            [sys.executable, "-I", str(ROOT / "gate"), "--repo", str(repo), "--profile",
             str(profile), "--base", base, *case.options],
            capture_output=True, text=True, env={**os.environ, "LLM_HOME": str(home)},
        )  # fmt: skip
        reports = list(home.glob("gate/runs/*/*/gate.json"))
        if len(reports) != 1:
            return {"case": case.name, "caught": False, "found": done.stderr[-500:]}
        report = json.loads(reports[0].read_text())
        named = [r for r in report["results"] if r["id"].split(" ")[0] == case.expect]
        return {
            "case": case.name,
            "check": case.expect,
            "caught": any(r["status"] == case.status for r in named)
            and (case.status != "fail" or report["verdict"] == "fail"),
            "found": " / ".join(f"{r['status']}: {r['summary']}" for r in named),
            "seconds": round(time.monotonic() - start),
        }


def main(lagom: Path, names: list[str]) -> int:
    cases = [c for c in CASES if not names or c.name in names]
    with ThreadPoolExecutor(3) as pool:
        found = list(pool.map(lambda c: prove(c, lagom), cases))
    for row in found:
        print("caught " if row["caught"] else "MISSED ", json.dumps(row))
    missed = sum(not r["caught"] for r in found)
    print(f"{len(found) - missed} of {len(found)} planted defects caught")
    return 1 if missed else 0


if __name__ == "__main__":
    sys.exit(main(Path(sys.argv[1]).expanduser(), sys.argv[2:]))
