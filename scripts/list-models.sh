#!/usr/bin/env bash
set -euo pipefail

source "$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/env.sh"

echo "Project root:   ${PROJECT_ROOT}"
echo "Ollama host:    http://${OLLAMA_HOST}"
echo "Local store:    ${OLLAMA_MODELS}"
echo "Active model:   ${ACTIVE_MODEL}"
echo ""
echo "=== GGUF files in models/gguf/ ==="
ls -lh "${PROJECT_ROOT}/models/gguf/" | grep -E '\.gguf$' || echo "(none)"
echo ""
echo "=== Registered models in local Ollama store ==="
if curl -fsS "http://${OLLAMA_HOST}/api/tags" >/dev/null 2>&1; then
  OLLAMA_HOST="${OLLAMA_HOST}" OLLAMA_MODELS="${OLLAMA_MODELS}" ollama list
else
  echo "(project Ollama is not running — run ./scripts/start-ollama.sh)"
fi
