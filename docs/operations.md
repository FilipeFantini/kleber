# Operations: day-to-day commands

Run from inside the repo (`cd ~/Git/kleber`). `make help` lists everything.

## Turning it on and off

Nothing starts on login: the assistant only runs when it is turned on.

| I want to… | Command |
|---|---|
| Start everything (opens Docker if needed, oMLX + Hermes, model preloaded) | `kleber on` (~10 s with Docker already open) |
| Stop everything and free the memory | `kleber off` |
| Check the state | `kleber status` |

`kleber` works from any folder and runs the matching `make` target in the repo. `kleber` with no arguments lists its commands (`on`, `off`, `status`, `logs`, `chat`, `ask`, `stats`, `backup`, `gate`). It is a fixed list: destructive targets (`nuke`, `*-uninstall`) only run with `make` inside the repo.

Install once with `make cli` (copies `scripts/kleber` to `~/.local-llm/bin`, with the repo path filled in; rerun after moving the repo) and add `~/.local-llm/bin` to the end of the PATH in `~/.zshrc`:
```sh
export PATH="$PATH:$HOME/.local-llm/bin"
```

After a reboot, `kleber on` is all it takes: nothing starts on login, and Docker Desktop is opened automatically. `kleber off` leaves Docker Desktop open.

While everything is off, messages sent to the bot are kept by Telegram (for up to 24 h) and answered on the next `make on`.

## Local model (oMLX)

| I want to… | Command | Effect |
|---|---|---|
| Check whether it is up and the model is in memory | `make omlx-status` | server, LOADED/unloaded, memory |
| Free the memory now, without stopping | `make omlx-unload` | ~18 GB → ~1 GB; the next request reloads it (~6 s) |
| Have the model ready before using it | `make omlx-load` | loads the model right away |
| Stop only the server | `make omlx-stop` | everything freed; comes back with `omlx-start` or `make on` |
| Start only the server | `make omlx-start` | server comes up without the model (loads on demand) |
| Kill it now (hung, Mac slow) | `make omlx-kill` | launchd restarts the server without the model; to stop it for good, `make omlx-stop` |
| Read the log | `make omlx-logs` | `~/.local-llm/logs/omlx.log` |
| Web panel | http://127.0.0.1:8000/admin | local only; log in with the key in `~/.local-llm/omlx.key` |

Automatic: the model leaves memory by itself after **15 min without use** (`idle_timeout_seconds: 900` in `~/.local-llm/omlx/settings.json`). In the same file, `scheduler.max_concurrent_requests: 2` (default 8) caps parallel generation, so Hermes and the coding worker do not stack load on the fanless Mac. `server.gpu_keep_warm_interval: 0` (default 0.5) turns off the idle GPU ticks oMLX sends for 5 min after each request; the GPU sleeps sooner, and the first reply after a pause may start a few seconds later. Both trade speed for less heat; slower coding runs are accepted.

Without `make` (from any folder):
```sh
pkill -KILL -x omlx-server                                   # kill
launchctl bootout   gui/$(id -u)/com.local-llm.omlx           # stop
launchctl bootstrap gui/$(id -u) ~/.local-llm/launchd/com.local-llm.omlx.plist  # start
```

## Agent (Hermes, Docker)

| I want to… | Command |
|---|---|
| Start / stop / restart | `make up` / `make down` / `make restart` |
| Chat in the terminal | `make chat` |
| Quick question | `make ask Q="summarize /inbox/file.md"` (image: `IMG=/inbox/x.png`) |
| Any Hermes command | `make hermes A="tools list"` |
| Gateway log | `make logs` |
| Container memory, oMLX memory and swap | `make stats` |
| Backup (memory, skills, cron, config, secrets) | `make backup` → `~/.local-llm/backups/` |

Reminders ("remind me in 20 min to …") are delivered as `⏰ <text>` by a script, without the model, so they arrive exactly as written. They are a convenience, not something to rely on for critical reminders: creating them still depends on the model calling the tool, and nothing fires while the assistant is off.

The only Mac folder the agent can see is **`~/.local-llm/inbox`** (read-only, mounted as `/inbox`). To have it read a file, copy the file there.

## Performance: what to expect

- On AC power: 40 to 55 tokens/s. After `make on`, the first answer takes ~10 s: the model is preloaded and the Hermes prompt prefix comes back from the SSD cache. Later answers are faster.
- On battery with **Low Power Mode**: ~2.5× slower.
- The model uses 18 GB, up to ~21 GB with a very long prompt (121K tokens measured). The oMLX memory guard is set to `aggressive`: it loads even with a browser and Docker open, by compressing the memory of other apps. If the Mac gets slow: `make omlx-unload`.

## Coding worker (Pi + Qwen4)

The worker that implements code for the repos (ADR 0005). It uses the same model as Hermes, so both can be on at once; they then share the GPU and each one slows the other.

| I want to… | Command |
|---|---|
| Install or update Pi (pinned) | `make coding-install` |
| Download the model (~29 GB, pinned) | `make model-pull` |
| Run a task by hand in a repo | `kleber-pi -p "<task>"` (uses Qwen4 by default) |
| Use it from T3 Code | provider **Pi (local)**, model `omlx/Qwen4-35B-A3B-oQ3e-mtp` |

Qwen4 needs these settings in `~/.local-llm/omlx/model_settings.json` (or the oMLX admin page): Trust Remote Code on (its tokenizer is Python shipped with the model, identical to the official Qwen repository), SSD n-gram offload on, 4-bit TurboQuant KV cache, thinking budget 4,096 tokens, preserve thinking off. Without the last three, a long session is aborted by the memory guard at about 48K tokens. oMLX needs its `grammar` extra, which `make omlx-install` already includes.

The coding tasks that compare models are in `evals/`: `make evals-fetch` once, `make evals-validate`, then `make evals ARGS="--worker qwen"` (add `--context 65536` for another window). `--worker sonnet`, and the review of Lagom tasks, spend the Claude subscription. Runs stay in `~/.local-llm/coding/evals/`.

Task specs, raw outputs and timings of the first bake-off live in `~/.local-llm/coding/tasks/`; Pi sessions in `~/.local-llm/coding/pi/agent/sessions/`.

## Quality gate

Checks **one commit** against its base, in a disposable clone; the repository is only read (ADR 0007). Neither oMLX nor Docker has to be on.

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

## Where everything lives

| Path | Contents |
|---|---|
| `~/.local-llm/omlx/` | model, SSD KV cache (max 10 GB), oMLX settings |
| `~/.local-llm/hermes/` | memory, skills, sessions, cron, `config.yaml`, `.env` |
| `~/.local-llm/hermes/skills/personal/` | private skills (e.g. the owner's writing style); installed by hand, never in the repo |
| `~/.local-llm/gate/` | gate runs (`runs/<repo>/`), their log of numbers (`runs.jsonl`), gitleaks |
| `~/.local-llm/omlx.key` | local oMLX API key |
| `~/.local-llm/runtime/` | Python and the oMLX venv (managed by uv) |
| `~/.local-llm/launchd/com.local-llm.omlx.plist` | oMLX launchd job (outside `LaunchAgents`, which is why it does not start on login) |

Remove everything: `make nuke`.
