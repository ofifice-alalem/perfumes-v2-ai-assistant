#!/usr/bin/env bash
set -euo pipefail

source "$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/env.sh"

if [[ $# -lt 1 ]]; then
  echo "Usage: $0 <model-name>" >&2
  echo "Current ACTIVE_MODEL: ${ACTIVE_MODEL}" >&2
  exit 1
fi

NEW_MODEL="$1"

# Register if not present in the local Ollama store yet
if ! curl -fsS "http://${OLLAMA_HOST}/api/tags" >/dev/null 2>&1; then
  "${SCRIPT_DIR}/start-ollama.sh"
fi

EXISTS="$(OLLAMA_HOST="${OLLAMA_HOST}" OLLAMA_MODELS="${OLLAMA_MODELS}" ollama list | awk 'NR>1 {print $1}' | grep -Fx "${NEW_MODEL}" || true)"
if [[ -z "${EXISTS}" ]]; then
  "${SCRIPT_DIR}/register-model.sh" "${NEW_MODEL}"
fi

# Ensure .env exists, then update ACTIVE_MODEL
if [[ ! -f "${ENV_FILE}" && -f "${PROJECT_ROOT}/.env.example" ]]; then
  cp "${PROJECT_ROOT}/.env.example" "${ENV_FILE}"
fi

if grep -q '^ACTIVE_MODEL=' "${ENV_FILE}"; then
  sed -i "s|^ACTIVE_MODEL=.*|ACTIVE_MODEL=${NEW_MODEL}|" "${ENV_FILE}"
else
  printf '\nACTIVE_MODEL=%s\n' "${NEW_MODEL}" >> "${ENV_FILE}"
fi

echo "Switched ACTIVE_MODEL to '${NEW_MODEL}' in .env"
