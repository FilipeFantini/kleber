#!/bin/sh
# Pi pointed at the local oMLX, with its agent directory under ~/.local-llm/coding/pi.
C="__LLM_HOME__/coding/pi"
export PI_CODING_AGENT_DIR="$C/agent" PI_OFFLINE=1
exec "$C/node_modules/.bin/pi" "$@"
