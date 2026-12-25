"""Runs the profile's commands in the checkout, with an environment built from scratch."""

from __future__ import annotations

import contextlib
import os
import re
import shutil
import signal
import subprocess
import time
from collections.abc import Iterator
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

from profiles import Check
from results import Result

ANSI = re.compile(r"\x1b\[[0-9;?]*[A-Za-z]")
KEEP = 60  # lines of output worth reading after a failure
RUNNING: set[int] = set()  # process groups started and not finished
PASSED_THROUGH = ("PATH", "LANG", "TMPDIR", "USER", "UV_CACHE_DIR", "UV_PYTHON_INSTALL_DIR")


def clean_env(home: Path, extra: dict[str, str]) -> dict[str, str]:
    """Only named variables pass: a token exported in the shell does not reach the tests."""
    env = {k: os.environ[k] for k in PASSED_THROUGH if k in os.environ}
    env.setdefault("LANG", "en_US.UTF-8")
    return {**env, "HOME": str(home), "DO_NOT_TRACK": "1", "NO_COLOR": "1", **extra}


def shell(script: str, cwd: Path, env: dict[str, str], timeout: float) -> tuple[int | None, str]:
    """The exit code (None on timeout) and the combined output.

    pipefail: `pytest | tail` must fail when pytest does.
    """
    process = subprocess.Popen(
        # nice: the gate yields the processor to whatever else the computer is doing.
        ["nice", "-n", "10", "bash", "-euo", "pipefail", "-c", script],
        cwd=cwd,
        env=env,
        stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        errors="replace",
        start_new_session=True,
    )
    RUNNING.add(process.pid)
    try:
        output, _ = process.communicate(timeout=timeout)
        return process.returncode, ANSI.sub("", output)
    except subprocess.TimeoutExpired:
        os.killpg(process.pid, signal.SIGKILL)  # the whole group, not only bash
        output, _ = process.communicate()
        return None, ANSI.sub("", output)
    finally:
        RUNNING.discard(process.pid)


def stop_all() -> None:
    """Ends what is still running: an interrupted gate leaves no tests behind."""
    for group in list(RUNNING):
        with contextlib.suppress(ProcessLookupError):
            os.killpg(group, signal.SIGKILL)


def tail(output: str) -> str:
    return "\n".join(output.rstrip().splitlines()[-KEEP:])


def run_all(checks: list[Check], jobs: int, cwd: Path, env: dict[str, str]) -> Iterator[Result]:
    """Every check, `jobs` at a time, each result as soon as it is known."""
    with ThreadPoolExecutor(jobs) as pool:
        try:
            for future in as_completed([pool.submit(run_check, c, cwd, env) for c in checks]):
                yield future.result()
        except BaseException:
            pool.shutdown(wait=False, cancel_futures=True)
            stop_all()
            raise


def run_check(check: Check, cwd: Path, env: dict[str, str]) -> Result:
    result = Result(check.id, "error", "", effect=check.effect, fix=check.fix)
    if missing := [p for p in check.needs if not shutil.which(p, path=env["PATH"])]:
        result.summary = f"not run: {', '.join(missing)} is not installed"
        result.fix = "Install the missing program; the check says nothing until it runs."
        return result
    start = time.monotonic()
    code, output = shell(check.run, cwd, {**env, **check.env}, check.timeout)
    result.seconds = round(time.monotonic() - start, 1)
    if code == 0:
        result.status, result.summary, result.fix = "pass", "ok", ""
    elif code is None:
        result.summary, result.output = f"stopped after {check.timeout} s", tail(output)
    else:
        result.status, result.summary, result.output = "fail", f"exit code {code}", tail(output)
    return result
