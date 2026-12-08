#!/usr/bin/env bash
# Creates ~/.local-llm/{hermes,inbox,backups} and renders config/.env without overwriting.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
LLM_HOME="${LLM_HOME:-$HOME/.local-llm}"
H="$LLM_HOME/hermes"

mkdir -p "$H" "$LLM_HOME/inbox" "$LLM_HOME/backups"
chmod 700 "$LLM_HOME" "$H"

[[ -f "$H/config.yaml" ]] || cp "$ROOT/config/hermes/config.yaml.tmpl" "$H/config.yaml"
[[ -f "$H/SOUL.md" ]] || cp "$ROOT/config/hermes/SOUL.md" "$H/SOUL.md"
# Hooks are always refreshed from the repo.
mkdir -p "$H/kleber" && install -m 644 "$ROOT/config/hermes/hooks/reminder_hook.py" "$H/kleber/reminder_hook.py"

if [[ ! -f "$H/.env" ]]; then
  (umask 077; cp "$ROOT/config/hermes/env.example" "$H/.env")
  if [[ -s "$LLM_HOME/omlx.key" ]]; then
    sed -i '' "s|^OMLX_API_KEY=.*|OMLX_API_KEY=$(cat "$LLM_HOME/omlx.key")|" "$H/.env"
  fi
fi
echo "ok: $H"
