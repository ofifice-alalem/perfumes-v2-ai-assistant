#!/usr/bin/env bash
set -euo pipefail

source "$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/env.sh"

if ! command -v ollama >/dev/null 2>&1; then
  echo "Error: 'ollama' binary not found in PATH." >&2
  exit 1
fi

if [[ -f "${PID_FILE}" ]]; then
  EXISTING_PID="$(cat "${PID_FILE}")"
  if kill -0 "${EXISTING_PID}" >/dev/null 2>&1; then
    echo "Project Ollama is already running (PID ${EXISTING_PID}) at http://${OLLAMA_HOST}"
    echo "Models store: ${OLLAMA_MODELS}"
    exit 0
  fi
  rm -f "${PID_FILE}"
fi

if curl -fsS "http://${OLLAMA_HOST}/api/tags" >/dev/null 2>&1; then
  echo "Error: Port ${OLLAMA_HOST} is already in use by another service." >&2
  exit 1
fi

nohup env \
  OLLAMA_HOST="${OLLAMA_HOST}" \
  OLLAMA_MODELS="${OLLAMA_MODELS}" \
  OLLAMA_KEEP_ALIVE="${OLLAMA_KEEP_ALIVE}" \
  OLLAMA_NUM_PARALLEL="${OLLAMA_NUM_PARALLEL}" \
  ollama serve >>"${LOG_FILE}" 2>&1 &

SERVER_PID=$!
echo "${SERVER_PID}" > "${PID_FILE}"

# Wait up to 15 seconds for server readiness
for _ in $(seq 1 30); do
  if ! kill -0 "${SERVER_PID}" >/dev/null 2>&1; then
    echo "Error: Ollama exited early. Check ${LOG_FILE}" >&2
    rm -f "${PID_FILE}"
    exit 1
  fi
  if curl -fsS "http://${OLLAMA_HOST}/api/tags" >/dev/null 2>&1; then
    echo "Started isolated Ollama server:"
    echo "  PID:           ${SERVER_PID}"
    echo "  Endpoint:      http://${OLLAMA_HOST}"
    echo "  OLLAMA_MODELS: ${OLLAMA_MODELS}"
    echo "  Log:           ${LOG_FILE}"
    exit 0
  fi
  sleep 0.5
done

echo "Error: Ollama did not become ready in time. Check ${LOG_FILE}" >&2
exit 1
