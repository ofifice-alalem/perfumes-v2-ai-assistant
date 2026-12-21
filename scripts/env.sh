#!/usr/bin/env bash
# Shared environment loader — resolves all paths relative to the repository root.

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(cd "${SCRIPT_DIR}/.." && pwd)"
ENV_FILE="${PROJECT_ROOT}/.env"

if [[ -f "${ENV_FILE}" ]]; then
  set -a
  # shellcheck disable=SC1090
  source "${ENV_FILE}"
  set +a
elif [[ -f "${PROJECT_ROOT}/.env.example" ]]; then
  set -a
  # shellcheck disable=SC1090
  source "${PROJECT_ROOT}/.env.example"
  set +a
fi

OLLAMA_HOST="${OLLAMA_HOST:-127.0.0.1:11435}"
OLLAMA_MODELS="${OLLAMA_MODELS:-./models/ollama}"
ACTIVE_MODEL="${ACTIVE_MODEL:-qwen3-4b:latest}"
OLLAMA_KEEP_ALIVE="${OLLAMA_KEEP_ALIVE:-10m}"
OLLAMA_NUM_PARALLEL="${OLLAMA_NUM_PARALLEL:-1}"

# Resolve relative OLLAMA_MODELS against PROJECT_ROOT so it never uses a global dir.
if [[ "${OLLAMA_MODELS}" != /* ]]; then
  OLLAMA_MODELS="${PROJECT_ROOT}/${OLLAMA_MODELS#./}"
fi

RUNTIME_DIR="${PROJECT_ROOT}/.runtime"
LOG_DIR="${PROJECT_ROOT}/logs"
PID_FILE="${RUNTIME_DIR}/ollama.pid"
LOG_FILE="${LOG_DIR}/ollama.log"

mkdir -p "${OLLAMA_MODELS}" "${RUNTIME_DIR}" "${LOG_DIR}"

export PROJECT_ROOT OLLAMA_HOST OLLAMA_MODELS ACTIVE_MODEL OLLAMA_KEEP_ALIVE OLLAMA_NUM_PARALLEL
