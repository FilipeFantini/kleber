# Operations: day-to-day commands

Run from inside the repo (`cd ~/Git/kleber`). `make help` lists everything.

## Turning it on and off

Nothing starts on login: the model only takes memory when it is turned on.

| I want to… | Command |
|---|---|
| Start the server and load the model | `kleber on` |
| Stop it and free the memory | `kleber off` |
| Check the state | `kleber status` |

`kleber` works from any folder; with no arguments it lists its commands. It is a fixed list: destructive targets (`nuke`, `omlx-uninstall`) only run with `make` inside the repo.

Install once with `make cli` (copies `scripts/kleber` to `~/.local-llm/bin`, with the repo path filled in; rerun after moving the repo) and add `~/.local-llm/bin` to the end of the PATH in `~/.zshrc`:
```sh
export PATH="$PATH:$HOME/.local-llm/bin"
```

## Changing the model

| I want to… | Command |
|---|---|
| See the models and which one is active | `kleber model` |
| Change the active one | `kleber model <name>`, then `kleber on` |
| Download it (pinned revision) | `make model-pull` |
| Measure it | `make bench`, then `make evals ARGS="--worker local"` |

A model is one file in `models/`; [Qwen4's](../models/qwen4.toml) is the example. `server = "omlx"` is started by `kleber on`. `server = "external"` is any other OpenAI-compatible server that is already running, such as LM Studio. A model's memory settings in oMLX (below) are not in the profile and are set by hand.

In T3 Code the worker is the provider **Pi (local)**, and the model has to be picked again there after a change.

## Local model (oMLX)

| I want to… | Command | Effect |
|---|---|---|
| Check whether it is up and the model is in memory | `make omlx-status` | server, LOADED/unloaded, memory |
| Free the memory now, without stopping | `make omlx-unload` | ~18 GB → ~1 GB; the next request reloads it (~6 s) |
| Have the model ready before using it | `make omlx-load` | loads the model right away |
| Stop only the server | `make omlx-stop` | everything freed; comes back with `omlx-start` or `kleber on` |
| Start only the server | `make omlx-start` | server comes up without the model (loads on demand) |
| Kill it now (hung, Mac slow) | `make omlx-kill` | launchd restarts the server without the model; to stop it for good, `make omlx-stop` |
| Read the log | `make omlx-logs` | `~/.local-llm/logs/omlx.log` |
| Web panel | http://127.0.0.1:8000/admin | local only; log in with the key in `~/.local-llm/omlx.key` |

Automatic: the model leaves memory by itself after **15 min without use** (`idle_timeout_seconds: 900` in `~/.local-llm/omlx/settings.json`). In the same file, `scheduler.max_concurrent_requests: 2` (default 8) caps parallel generation, to keep the load on the fanless Mac low. `server.gpu_keep_warm_interval: 0` (default 0.5) turns off the idle GPU ticks oMLX sends for 5 min after each request; the GPU sleeps sooner, and the first reply after a pause may start a few seconds later. Both trade speed for less heat; slower coding runs are accepted.

Without `make` (from any folder):
```sh
pkill -KILL -x omlx-server                                   # kill
launchctl bootout   gui/$(id -u)/com.local-llm.omlx           # stop
launchctl bootstrap gui/$(id -u) ~/.local-llm/launchd/com.local-llm.omlx.plist  # start
```

## Performance: what to expect

- On AC power: 40 to 55 tokens/s, falling to about 34 after an hour of continuous work.
- On battery with **Low Power Mode**: ~2.5× slower.
- The model uses 18 GB, up to ~21 GB with a very long prompt (121K tokens measured). The oMLX memory guard is set to `aggressive`: it loads even with a browser open, by compressing the memory of other apps. If the Mac gets slow: `make omlx-unload`.

## Coding worker (Pi + Qwen4)

The worker that implements code for the repos (ADR 0005), with the active model.

| I want to… | Command |
|---|---|
| Install or update Pi (pinned) | `make coding-install` |
| Run a task by hand in a repo | `kleber-pi -p "<task>"` |
| Use it from T3 Code | provider **Pi (local)**, model `omlx/Qwen4-35B-A3B-oQ3e-mtp` |

Qwen4 needs these settings in `~/.local-llm/omlx/model_settings.json` (or the oMLX admin page): Trust Remote Code on (its tokenizer is Python shipped with the model, identical to the official Qwen repository), SSD n-gram offload on, 4-bit TurboQuant KV cache, thinking budget 4,096 tokens, preserve thinking off. Without the last three, a long session is aborted by the memory guard at about 48K tokens. oMLX needs its `grammar` extra, which `make omlx-install` already includes.

The coding tasks that compare models are in `evals/`: `make evals-fetch` once, `make evals-validate`, then `make evals ARGS="--worker local"` (add `--context 65536` for another window). `--worker sonnet`, and the review of Lagom tasks, spend the Claude subscription. Runs stay in `~/.local-llm/coding/evals/`.

Task specs, raw outputs and timings of the first bake-off live in `~/.local-llm/coding/tasks/`; Pi sessions in `~/.local-llm/coding/pi/agent/sessions/`.

## Quality gate

Checks **one commit** against its base, in a disposable clone; the repository is only read (ADR 0007). The model does not have to be on.

| I want to… | Command |
|---|---|
| Install its one binary (gitleaks, pinned) | `make gate-install`, then `make cli` once |
| Check the last commit of the repo in this folder | `kleber gate` |
| Check another commit or base | `kleber gate --head <commit> --base <commit>` |
| Hold a task to its limits | `kleber gate --allow "tools/**" --protect "tools/tests/test_new.py"` |
| Run every check, not only the related ones | `kleber gate --all` |
| Test the gate itself / prove it catches planted defects | `make gate-test` / `make gate-prove` |

Exit codes: `0` pass, `1` fail, `2` no verdict (a check could not run, or uncommitted changes). A **flag** does not fail the gate: it is for the reviewer. The last line printed is the path of `gate.md`; `gate.json` beside it holds the same for programs.

To add a repository, write `gate/profiles/<folder name>.toml`; [Lagom's](../gate/profiles/lagom.toml) is the example. The gate runs the commit's code with the user's permissions, so it is not for commits from strangers.

## Report

`kleber report`, inside any GitHub repository, writes a page on how its merged pull requests turned out: which ones needed a fix, how soon, where the fixes land, and the gate's evidence for the latest ones (ADR 0008). It needs `gh` signed in and an up to date `git fetch`; it needs no profile and no model.

| I want to… | Command |
|---|---|
| The last 90 days | `kleber report` |
| Another period, or more rows | `kleber report --days 30 --rows 40` |
| Fill in the evidence of a merged change | `kleber gate --head <merge commit> --base <merge commit>^` |

The last line printed is the path of the page; `report.json` beside it holds the numbers for programs and agents. To make the page exact, a fix says which change introduced the defect: `Introduced in #123`.

## Where everything lives

| Path | Contents |
|---|---|
| `~/.local-llm/omlx/` | model, SSD KV cache (max 10 GB), oMLX settings |
| `~/.local-llm/gate/` | gate runs (`runs/<repo>/`), their log of numbers (`runs.jsonl`), gitleaks |
| `~/.local-llm/report/<repo>/` | the report's page and its JSON |
| `~/.local-llm/omlx.key` | local oMLX API key |
| `~/.local-llm/runtime/` | Python and the oMLX venv (managed by uv) |
| `~/.local-llm/launchd/com.local-llm.omlx.plist` | oMLX launchd job (outside `LaunchAgents`, which is why it does not start on login) |

Remove everything: `make nuke`.
