# Operations: day-to-day commands

Run from inside the repo (`cd ~/Git/kleber`). `make help` lists everything.

## Turning it on and off

Nothing starts on login: the assistant only runs when it is turned on.

| I want to… | Command |
|---|---|
| Start everything (opens Docker if needed, oMLX + Hermes, model preloaded) | `kleber on` (~10 s with Docker already open) |
| Stop everything and free the memory | `kleber off` |
| Check the state | `kleber status` |

`kleber` works from any folder and runs the matching `make` target in the repo. `kleber` with no arguments lists its commands (`on`, `off`, `status`, `logs`, `chat`, `ask`, `stats`, `backup`). It is a fixed list: destructive targets (`nuke`, `*-uninstall`) only run with `make` inside the repo.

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
| Free the memory now, without stopping | `make omlx-unload` | ~16 GB → ~1 GB; the next request reloads it (~6 s) |
| Have the model ready before using it | `make omlx-load` | loads the 15 GB right away |
| Stop only the server | `make omlx-stop` | everything freed; comes back with `omlx-start` or `make on` |
| Start only the server | `make omlx-start` | server comes up without the model (loads on demand) |
| Kill it now (hung, Mac slow) | `make omlx-kill` | launchd restarts the server without the model; to stop it for good, `make omlx-stop` |
| Read the log | `make omlx-logs` | `~/.local-llm/logs/omlx.log` |
| Web panel | http://127.0.0.1:8000/admin | local only; log in with the key in `~/.local-llm/omlx.key` |

Automatic: the model leaves memory by itself after **15 min without use** (`idle_timeout_seconds: 900` in `~/.local-llm/omlx/settings.json`).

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

- On AC power: ~43 tokens/s. After `make on`, the first answer takes ~10 s: the model is preloaded and the Hermes prompt prefix comes back from the SSD cache. Later answers are faster.
- On battery with **Low Power Mode**: ~2.5× slower.
- The model uses 16–18 GB. The oMLX memory guard is set to `aggressive`: it loads even with a browser and Docker open, by compressing the memory of other apps. If the Mac gets slow: `make omlx-unload`.

## Coding worker (Pi + Qwen4)

The worker that implements code for the repos (ADR 0005). It runs Qwen4, not Gemma, and the two models do not fit in memory together: use the worker with Hermes off, or expect oMLX to refuse the second model.

| I want to… | Command |
|---|---|
| Install or update Pi (pinned) | `make coding-install` |
| Download the model (~29 GB, pinned) | `make model-pull MODEL_REPO=mlx-community/Qwen4-35B-A3B-oQ3e-mtp MODEL_REVISION=95e250a45e26d247056b33964ccea908bc3ac1cf` |
| Run a task by hand in a repo | `kleber-pi -p "<task>"` (uses Qwen4 by default) |
| Use it from T3 Code | provider **Pi (local)**, model `omlx/Qwen4-35B-A3B-oQ3e-mtp` |

Qwen4 needs these settings in `~/.local-llm/omlx/model_settings.json` (or the oMLX admin page): Trust Remote Code on (its tokenizer is Python shipped with the model, identical to the official Qwen repository), SSD n-gram offload on, 4-bit TurboQuant KV cache, thinking budget 4,096 tokens, preserve thinking off. Without the last three, a long session is aborted by the memory guard at about 48K tokens. oMLX needs its `grammar` extra, which `make omlx-install` already includes.

Task specs, raw outputs and timings live in `~/.local-llm/coding/tasks/`; Pi sessions in `~/.local-llm/coding/pi/agent/sessions/`.

## Where everything lives

| Path | Contents |
|---|---|
| `~/.local-llm/omlx/` | model, SSD KV cache (max 10 GB), oMLX settings |
| `~/.local-llm/hermes/` | memory, skills, sessions, cron, `config.yaml`, `.env` |
| `~/.local-llm/hermes/skills/personal/` | private skills (e.g. the owner's writing style); installed by hand, never in the repo |
| `~/.local-llm/omlx.key` | local oMLX API key |
| `~/.local-llm/runtime/` | Python and the oMLX venv (managed by uv) |
| `~/.local-llm/launchd/com.local-llm.omlx.plist` | oMLX launchd job (outside `LaunchAgents`, which is why it does not start on login) |

Remove everything: `make nuke`.
