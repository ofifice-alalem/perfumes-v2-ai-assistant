#!/usr/bin/env bash
set -euo pipefail

source "$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/env.sh"

MODEL_NAME="${1:-${ACTIVE_MODEL}}"

if ! curl -fsS "http://${OLLAMA_HOST}/api/tags" >/dev/null 2>&1; then
  "${SCRIPT_DIR}/start-ollama.sh"
fi

echo "Chatting with '${MODEL_NAME}' (thinking off, timings on). Type /bye to exit."
exec env OLLAMA_HOST="${OLLAMA_HOST}" OLLAMA_MODELS="${OLLAMA_MODELS}" \
  ollama run --think=false --verbose "${MODEL_NAME}"
