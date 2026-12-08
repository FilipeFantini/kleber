#!/usr/bin/env bash
# Run by the launchd job. Copied to ~/.local-llm/bin/omlx-run by `make omlx-service`.
# Loopback only: Hermes in Docker Desktop reaches it via host.docker.internal.
# (VPS phase: switch --host to the Tailscale IP and restrict with an ACL.)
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
