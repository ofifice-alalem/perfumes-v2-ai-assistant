#!/usr/bin/env bash
set -euo pipefail

source "$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/env.sh"

API_HOST="${API_HOST:-127.0.0.1}"
API_PORT="${API_PORT:-8000}"

PYTHON_BIN="${PROJECT_ROOT}/.venv/bin/python"
if [[ ! -x "${PYTHON_BIN}" ]]; then
  PYTHON_BIN="$(command -v python3)"
fi

if ! curl -fsS "http://${OLLAMA_HOST}/api/tags" >/dev/null 2>&1; then
  echo "Project Ollama is not running; starting it first..."
  "${SCRIPT_DIR}/start-ollama.sh"
fi

echo "Starting Sales AI API on http://${API_HOST}:${API_PORT}"
echo "  Ollama endpoint: http://${OLLAMA_HOST}"
echo "  Active model:    ${ACTIVE_MODEL}"

cd "${PROJECT_ROOT}"
exec "${PYTHON_BIN}" -m uvicorn app.main:app --host "${API_HOST}" --port "${API_PORT}" --reload
