#!/bin/sh
# Runs the model switch with the isolated Python and uv cache. Called by `kleber model` and make.
REPO="$(cd "$(dirname "$0")/.." && pwd)"
export LLM_HOME="${LLM_HOME:-$HOME/.local-llm}"
export UV_PYTHON_INSTALL_DIR="$LLM_HOME/runtime/python" UV_CACHE_DIR="$LLM_HOME/runtime/uv-cache"
exec uv run --no-project --quiet --managed-python --python 3.13 python -I "$REPO/scripts/model.py" "$@"
