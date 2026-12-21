#!/usr/bin/env bash
set -euo pipefail

source "$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/env.sh"

if [[ ! -f "${PID_FILE}" ]]; then
  echo "No project Ollama PID file found."
  exit 0
fi

PID="$(cat "${PID_FILE}")"

if kill -0 "${PID}" >/dev/null 2>&1; then
  kill "${PID}"
  for _ in $(seq 1 20); do
    if ! kill -0 "${PID}" >/dev/null 2>&1; then
      break
    fi
    sleep 0.25
  done
  if kill -0 "${PID}" >/dev/null 2>&1; then
    kill -9 "${PID}" || true
  fi
  echo "Stopped project Ollama (PID ${PID})."
else
  echo "Process ${PID} was not running."
fi

rm -f "${PID_FILE}"
