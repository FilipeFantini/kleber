#!/usr/bin/env bash
# Backup of memory, skills, cron, config and sessions. Includes secrets (.env, auth.json):
# the archive lives in ~/.local-llm/backups with mode 600 and never goes to Git.
set -euo pipefail
LLM_HOME="${LLM_HOME:-$HOME/.local-llm}"
OUT="$LLM_HOME/backups/hermes-$(date +%Y%m%d-%H%M%S).tar.gz"
(umask 077; tar -C "$LLM_HOME" --exclude 'hermes/cache' --exclude 'hermes/logs' -czf "$OUT" hermes)
ls -lh "$OUT"
