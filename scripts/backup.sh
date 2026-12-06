#!/usr/bin/env bash
# Backup de memória, skills, cron, config e sessões. Inclui segredos (.env, auth.json):
# o arquivo fica em ~/.local-llm/backups com permissão 600 e nunca vai para o Git.
set -euo pipefail
LLM_HOME="${LLM_HOME:-$HOME/.local-llm}"
OUT="$LLM_HOME/backups/hermes-$(date +%Y%m%d-%H%M%S).tar.gz"
(umask 077; tar -C "$LLM_HOME" --exclude 'hermes/cache' --exclude 'hermes/logs' -czf "$OUT" hermes)
ls -lh "$OUT"
