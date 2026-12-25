#!/bin/sh
# Runs the gate with the isolated Python and uv cache, from any folder. Called by `kleber gate`.
REPO="$(cd "$(dirname "$0")/.." && pwd)"
export LLM_HOME="${LLM_HOME:-$HOME/.local-llm}"
export UV_PYTHON_INSTALL_DIR="$LLM_HOME/runtime/python" UV_CACHE_DIR="$LLM_HOME/runtime/uv-cache"
# -I: neither the current folder nor PYTHONPATH can shadow the gate's own modules.
exec uv run --no-project --quiet --managed-python --python 3.13 python -I "$REPO/gate" "$@"
