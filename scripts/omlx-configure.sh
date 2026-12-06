#!/usr/bin/env bash
# Persiste em ~/.omlx/settings.json: model dir, API key, teto do cache SSD.
# CLI flags do `omlx serve` gravam settings (README do oMLX). Validar na Fase 1.
set -euo pipefail
LLM_HOME="${LLM_HOME:-$HOME/.local-llm}"
OMLX_HOME="${OMLX_HOME:-$HOME/.omlx}"
mkdir -p "$LLM_HOME" "$OMLX_HOME/models"
chmod 700 "$LLM_HOME"

KEY_FILE="$LLM_HOME/omlx.key"
if [[ ! -s "$KEY_FILE" ]]; then
  (umask 077; openssl rand -hex 32 > "$KEY_FILE")
fi

echo "Rodando 'omlx serve' uma vez para gravar settings; Ctrl+C quando aparecer 'Uvicorn running'."
omlx serve \
  --host 127.0.0.1 --port 8000 \
  --model-dir "$OMLX_HOME/models" \
  --api-key "$(cat "$KEY_FILE")" \
  --paged-ssd-cache-dir "$OMLX_HOME/cache" \
  --paged-ssd-cache-max-size 10GB \
  --memory-guard safe
