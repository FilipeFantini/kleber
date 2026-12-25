"""kleber report: one page on the quality of a repository's pull requests. No model takes part.

Works on any GitHub repository, with or without a gate profile. Needs `gh`, signed in.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from datetime import UTC, datetime
from pathlib import Path

import history
import page
from repo import git


def run(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(prog="kleber report", description=__doc__)
    parser.add_argument("--repo", type=Path, default=Path.cwd(), help="default: this folder")
    parser.add_argument("--days", type=int, default=90, help="merged in the last N days (90)")
    parser.add_argument("--rows", type=int, default=15, help="pull requests listed (15)")
    args = parser.parse_args(argv)

    home = Path(os.environ.get("LLM_HOME", Path.home() / ".local-llm"))
    # A worktree's folder has any name; the main repository's folder names the project.
    common = git(args.repo, "rev-parse", "--path-format=absolute", "--git-common-dir").strip()
    name = Path(common).parent.name
    pulls, fixes = history.collect(args.repo, home / "gate" / "runs.jsonl", name)
    now = datetime.now(UTC)
    numbers = history.summary(pulls, fixes, now, args.days)

    folder = home / "report" / name
    folder.mkdir(parents=True, exist_ok=True)
    listed = [
        {"number": p.number, "title": p.title, "url": p.url, "merged": p.merged.isoformat(),
         "state": p.state(now), "fixed_by": p.fixed_by, "days_to_fix": p.days_to_fix,
         "first_ci": p.first_ci, "gate": p.gate and p.gate["verdict"]}
        for p in pulls if p.files
    ]  # fmt: skip
    data = {"repo": name, **numbers, "list": listed, "traces": [vars(f) for f in fixes]}
    (folder / "report.json").write_text(json.dumps(data, indent=2) + "\n")
    target = folder / "index.html"
    target.write_text(page.render(name, numbers, pulls, now, args.rows))
    print(f"{len(pulls)} pull requests, {len(fixes)} fixes", file=sys.stderr)
    print(target)
    return 0
