"""What a check returns, how the verdict is reached, and the two reports."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any

SCHEMA = 1
VERDICTS = {"pass": 0, "fail": 1, "incomplete": 2}


@dataclass
class Result:
    id: str
    status: str  # pass | fail | flag | error
    summary: str
    effect: str = "block"
    seconds: float = 0.0
    details: list[str] = field(default_factory=list)
    metrics: dict[str, float] = field(default_factory=dict)
    fix: str = ""
    output: str = ""


def verdict(results: list[Result]) -> str:
    """A blocking failure decides first; a blocking check that could not run is never a pass."""
    blocking = [r for r in results if r.effect == "block"]
    if any(r.status == "fail" for r in blocking):
        return "fail"
    if any(r.status == "error" for r in blocking):
        return "incomplete"
    return "pass"


def as_json(meta: dict[str, Any], results: list[Result]) -> dict[str, Any]:
    return {
        "schema": SCHEMA,
        "verdict": verdict(results),
        **meta,
        "results": [asdict(r) for r in results],
    }


def as_markdown(report: dict[str, Any]) -> str:
    """The reviewer's page: the verdict, what needs a look, and what nothing checked."""
    results = report["results"]
    lines = [
        f"# Gate: {report['verdict']}",
        "",
        f"`{report['repo']}` · commit `{report['head'][:12]}` against `{report['base'][:12]}` · "
        f"{report['files']} file(s) · {report['seconds']:.0f} s",
        "",
        "| Check | Result | Time |",
        "|---|---|---|",
    ]
    for r in results:
        label = r["status"] if r["effect"] == "block" else f"{r['status']} (informs)"
        summary = r["summary"].replace("|", "\\|")
        lines.append(f"| {r['id']} | {label}: {summary} | {r['seconds']:.0f} s |")
    for r in results:
        if r["status"] == "pass":
            continue
        lines += ["", f"## {r['id']}: {r['status']}", "", r["summary"]]
        lines += ["", *(f"- {d}" for d in r["details"])] if r["details"] else []
        lines += ["", f"**To fix:** {r['fix']}"] if r["fix"] else []
        # Indented rather than fenced: the output may hold a fence of its own.
        lines += ["", *(f"    {line}" for line in r["output"].splitlines())] if r["output"] else []
    lines += ["", "## Not checked here", "", *(f"- {n}" for n in report["not_covered"]), ""]
    return "\n".join(lines)
