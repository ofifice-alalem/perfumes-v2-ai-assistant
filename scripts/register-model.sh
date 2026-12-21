#!/usr/bin/env bash
set -euo pipefail

source "$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/env.sh"

MODEL_NAME="${1:-${ACTIVE_MODEL}}"
REGISTRY="${PROJECT_ROOT}/models/registry.json"

if [[ ! -f "${REGISTRY}" ]]; then
  echo "Error: Registry file not found: ${REGISTRY}" >&2
  exit 1
fi

MODELFILE_REL="$(python3 -c '
import json, sys
data = json.load(open(sys.argv[1], encoding="utf-8"))
target = sys.argv[2]
for m in data.get("models", []):
    if m.get("name") == target:
        print(m.get("modelfile", ""))
        break
' "${REGISTRY}" "${MODEL_NAME}")"

if [[ -z "${MODELFILE_REL}" ]]; then
  echo "Error: Model '${MODEL_NAME}' not found in ${REGISTRY}." >&2
  exit 1
fi

MODELFILE_ABS="${PROJECT_ROOT}/${MODELFILE_REL}"
if [[ ! -f "${MODELFILE_ABS}" ]]; then
  echo "Error: Modelfile not found: ${MODELFILE_ABS}" >&2
  exit 1
fi

if ! curl -fsS "http://${OLLAMA_HOST}/api/tags" >/dev/null 2>&1; then
  echo "Project Ollama is not running; starting it first..."
  "${SCRIPT_DIR}/start-ollama.sh"
fi

echo "Registering '${MODEL_NAME}' into local store (${OLLAMA_MODELS})..."
(
  cd "$(dirname "${MODELFILE_ABS}")"
  OLLAMA_HOST="${OLLAMA_HOST}" OLLAMA_MODELS="${OLLAMA_MODELS}" \
    ollama create "${MODEL_NAME}" -f "$(basename "${MODELFILE_ABS}")"
)

echo "Registered '${MODEL_NAME}' successfully."
