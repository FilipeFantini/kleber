"""kleber gate: checks one commit of any repository that has a profile, and writes the evidence.

Exit codes: 0 pass, 1 fail, 2 no verdict (a check could not run, or bad input).
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import signal
import sys
import time
from datetime import UTC, datetime
from pathlib import Path

import commands
import measures
import profiles
import report
import results
from repo import Diff, GateError, checkout, git, is_dirty

HERE = Path(__file__).resolve().parent


def arguments(argv: list[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(prog="kleber gate", description=__doc__)
    parser.add_argument("--repo", type=Path, default=Path.cwd(), help="default: this folder")
    parser.add_argument("--head", default="HEAD", help="the commit to check")
    parser.add_argument("--base", help="what it is compared with (default: the profile's)")
    parser.add_argument("--profile", help="a name in gate/profiles, or a path to a .toml")
    parser.add_argument("--allow", action="append", default=[], metavar="GLOB",
                        help="only these paths may change (repeatable)")  # fmt: skip
    parser.add_argument("--protect", action="append", default=[], metavar="GLOB",
                        help="these paths may not change (repeatable)")  # fmt: skip
    parser.add_argument("--all", action="store_true", help="run every check, not only the related")
    parser.add_argument("--jobs", type=int, default=3, help="checks at the same time (default 3)")
    parser.add_argument("--no-mutation", action="store_true", help="skip the slowest measure")
    parser.add_argument("--allow-dirty", action="store_true",
                        help="check the commit even if there are uncommitted changes")  # fmt: skip
    return parser.parse_args(argv)


def find_profile(name: str | None, repo: Path) -> Path:
    if name and name.endswith(".toml"):
        return Path(name)
    # A worktree's folder has any name; the main repository's folder names the project.
    common = git(repo, "rev-parse", "--path-format=absolute", "--git-common-dir").strip()
    path = HERE / "profiles" / f"{name or Path(common).parent.name}.toml"
    if not path.is_file():
        known = ", ".join(sorted(p.stem for p in path.parent.glob("*.toml")))
        raise GateError(f"no profile {path.stem}; there is one for: {known}")
    return path


def run(args: argparse.Namespace) -> int:
    started = time.monotonic()
    home = Path(os.environ.get("LLM_HOME", Path.home() / ".local-llm")) / "gate"
    repo = Path(git(args.repo, "rev-parse", "--show-toplevel").strip())
    if is_dirty(repo) and not args.allow_dirty:
        raise GateError("uncommitted changes: commit them first, the evidence is tied to a commit")
    profile = profiles.load(find_profile(args.profile, repo))
    diff = Diff.between(repo, args.base or profile.base, args.head)
    # Commits that cancel out leave no changed file, and still carry a secret in the history.
    if diff.head == diff.base:
        raise GateError(
            f"nothing to check: {diff.head[:12]} is already in {args.base or profile.base}"
        )

    stamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%S")
    folder = home / "runs" / profile.name / f"{stamp}-{diff.head[:12]}"
    tree, scratch, data = folder / "tree", folder / "scratch", folder / "coverage"
    for path in (home / "home", scratch, data):
        path.mkdir(parents=True, exist_ok=True)
    env = commands.clean_env(home / "home", {
        **profile.env,
        "PATH": f"{home / 'bin'}:{os.environ.get('PATH', '')}",
        "KLEBER_BASE": diff.base,
        "KLEBER_HEAD": diff.head,
        "KLEBER_TMP": str(scratch),
        "KLEBER_COVERAGE": str(data),
    })  # fmt: skip

    def say(result: results.Result) -> None:
        print(f"  {result.status:<5} {result.id:<22} {result.seconds:>5.0f} s  {result.summary}",
              file=sys.stderr, flush=True)  # fmt: skip
        found.append(result)

    found: list[results.Result] = []
    try:
        checkout(repo, diff.head, tree)
        if args.allow or args.protect:
            say(measures.scope(diff, args.allow, args.protect))
        if profile.weakening:
            say(measures.weakened(diff, profile.tests, profile.weakening))
        if profile.complexity:
            say(
                measures.complexity(
                    diff, profile.complexity, profile.tests, scratch / "complexity", env
                )
            )
        chosen, unclaimed = profiles.select(profile, diff.paths)
        checks = profile.checks if args.all else chosen
        for result in commands.run_all(checks, args.jobs, tree, env):
            say(result)
        if profile.coverage:
            result, ran = measures.coverage(diff, profile.coverage, profile.tests, data, tree, env)
            say(result)
            for rule in [] if args.no_mutation else profile.mutation:
                if mutated := measures.mutation(rule, ran, tree, env):
                    say(mutated)
        stale = []
        if profile.mirrors:
            source = diff.text(diff.base, profile.mirrors.path)
            if hashlib.sha256(source.encode()).hexdigest() != profile.mirrors.sha256:
                stale = [f"The profile may be out of date: {profile.mirrors.path} changed"]
                print(f"  note  {stale[0]}", file=sys.stderr)
    finally:
        commands.stop_all()
        shutil.rmtree(tree, ignore_errors=True)
        shutil.rmtree(scratch, ignore_errors=True)

    meta = {
        "repo": profile.name,
        "base": diff.base,
        "head": diff.head,
        "files": len(diff.changes),
        "unclaimed": unclaimed,
        "seconds": round(time.monotonic() - started, 1),
        "at": stamp,
        "profile_sha256": profile.sha256,
        "gate_commit": git(HERE, "rev-parse", "HEAD").strip(),
        "gate_dirty": is_dirty(HERE),
        "not_covered": stale + profile.not_covered,
    }
    report = results.as_json(meta, found)
    (folder / "gate.json").write_text(json.dumps(report, indent=2) + "\n")
    (folder / "gate.md").write_text(results.as_markdown(report))
    # Numbers only: output and paths stay in the run's own folder.
    event = {k: v for k, v in meta.items() if k not in ("unclaimed", "not_covered")}
    event |= {"verdict": report["verdict"], "checks": [
        {"id": r.id, "status": r.status, "seconds": r.seconds, **r.metrics} for r in found
    ]}  # fmt: skip
    with (home / "runs.jsonl").open("a") as log:
        log.write(json.dumps(event) + "\n")
    print(f"{report['verdict']}  {folder / 'gate.md'}")
    return results.VERDICTS[report["verdict"]]


if __name__ == "__main__":
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(2))  # so that the clean-up runs
    try:
        if sys.argv[1:2] == ["report"]:
            sys.exit(report.run(sys.argv[2:]))
        sys.exit(run(arguments(sys.argv[1:])))
    except GateError as error:
        print(f"kleber gate: {error}", file=sys.stderr)
        sys.exit(2)
