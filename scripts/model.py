"""The model behind the coding agent: list the profiles in models/, show one, change the active one.

model.py              list
model.py <name>       make it the active model
model.py --get <key>  one value of the active profile, for the Makefile and scripts
"""

from __future__ import annotations

import json
import os
import sys
import tomllib
import urllib.request
from pathlib import Path
from typing import Any

PROFILES = Path(__file__).resolve().parents[1] / "models"
HOME = Path(os.environ.get("LLM_HOME", Path.home() / ".local-llm"))
DEFAULT = "qwen4"
REQUIRED = {"label", "id", "server", "base_url", "context", "max_tokens"}
KNOWN = REQUIRED | {"key_file", "thinking", "input", "download"}


def load(name: str) -> dict[str, Any]:
    path = PROFILES / f"{name}.toml"
    if not path.is_file():
        known = ", ".join(sorted(p.stem for p in PROFILES.glob("*.toml")))
        raise SystemExit(f"kleber model: no profile '{name}'; there is: {known}")
    profile = tomllib.loads(path.read_text())
    if missing := REQUIRED - profile.keys():
        raise SystemExit(f"{path.name}: missing {', '.join(sorted(missing))}")
    if unknown := profile.keys() - KNOWN:
        raise SystemExit(f"{path.name}: unknown {', '.join(sorted(unknown))}")
    if profile["server"] not in ("omlx", "external"):
        raise SystemExit(f"{path.name}: server is 'omlx' or 'external'")
    return profile


def active(home: Path = HOME) -> str:
    chosen = home / "coding" / "model"
    return chosen.read_text().strip() if chosen.is_file() else DEFAULT


def provider(name: str, profile: dict[str, Any]) -> str:
    """Pi's name for the server. An external one is named after its profile."""
    return "omlx" if profile["server"] == "omlx" else name


def pi_config(
    name: str, profile: dict[str, Any], home: Path
) -> tuple[dict[str, Any], dict[str, Any]]:
    """Pi's models.json and settings.json for one model."""
    key = profile.get("key_file")
    model = {
        "id": profile["id"],
        "name": profile["label"],
        "input": profile.get("input", ["text"]),
        "contextWindow": profile["context"],
        "maxTokens": profile["max_tokens"],
        "cost": {"input": 0, "output": 0, "cacheRead": 0, "cacheWrite": 0},
    }
    server = {
        "baseUrl": profile["base_url"],
        "api": "openai-completions",
        "apiKey": f"!cat {home / key}" if key else "none",
        "models": [model],
    }
    where = provider(name, profile)
    return {"providers": {where: server}}, {
        "defaultProvider": where,
        "defaultModel": profile["id"],
        "defaultThinkingLevel": profile.get("thinking", "off"),
        "quietStartup": True,
    }


def unload(profile: dict[str, Any], home: Path) -> None:
    """Two models do not fit in memory. When the server is off there is nothing to free."""
    if profile["server"] != "omlx" or not (home / "omlx.key").is_file():
        return
    request = urllib.request.Request(
        f"{profile['base_url']}/models/{profile['id']}/unload",
        method="POST",
        headers={"Authorization": f"Bearer {(home / 'omlx.key').read_text().strip()}"},
    )
    try:
        urllib.request.urlopen(request, timeout=30).close()
    except OSError:
        pass


def use(name: str, home: Path = HOME) -> None:
    profile = load(name)
    before = active(home)
    if before != name and (PROFILES / f"{before}.toml").is_file():
        unload(load(before), home)
    models, settings = pi_config(name, profile, home)
    agent = home / "coding" / "pi" / "agent"
    agent.mkdir(parents=True, exist_ok=True)
    (agent / "models.json").write_text(json.dumps(models, indent=2) + "\n")
    (agent / "settings.json").write_text(json.dumps(settings, indent=2) + "\n")
    (home / "coding" / "model").write_text(name + "\n")


def downloaded(profile: dict[str, Any], home: Path) -> str:
    if profile["server"] != "omlx":
        return "external"
    there = (home / "omlx" / "models" / profile["id"]).is_dir()
    return "on disk" if there else "not downloaded (make model-pull after choosing it)"


def main(args: list[str]) -> int:
    if args[:1] == ["--get"]:
        value: Any = load(active())
        for part in args[1].split("."):
            value = value.get(part, "")
        print(value)
    elif args == ["--active"]:
        print(active())
    elif args:
        use(args[0])
        print(f"  active model: {args[0]} ({load(args[0])['label']})")
    else:
        for path in sorted(PROFILES.glob("*.toml")):
            profile = load(path.stem)
            mark = "*" if path.stem == active() else " "
            print(f"  {mark} {path.stem:<14} {profile['label']} · {profile['context']:,} tokens"
                  f" · {downloaded(profile, HOME)}")  # fmt: skip
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
