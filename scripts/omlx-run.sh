#!/usr/bin/env bash
# Executado pelo LaunchAgent. Copiado para ~/.local-llm/bin/omlx-run por `make omlx-service`.
# Só loopback: o Hermes no Docker Desktop chega via host.docker.internal.
# (Fase VPS: trocar --host pelo IP Tailscale e restringir por ACL.)
set -euo pipefail
L="${LLM_HOME:-$HOME/.local-llm}"
exec "$L/bin/omlx" serve \
  --base-path "$L/omlx" \
  --model-dir "$L/omlx/models" \
  --host 127.0.0.1 --port 8000 \
  --api-key "$(cat "$L/omlx.key")" \
  --paged-ssd-cache-dir "$L/omlx/cache" \
  --paged-ssd-cache-max-size 10GB \
  --no-hf-cache \
  --memory-guard aggressive
