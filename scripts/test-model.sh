#!/usr/bin/env bash
set -euo pipefail

source "$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/env.sh"

MODEL_NAME="${1:-${ACTIVE_MODEL}}"
PROMPT="${2:-قل مرحباً في جملة واحدة فقط.}"

PAYLOAD="$(python3 -c '
import json, sys
print(json.dumps({
    "model": sys.argv[1],
    "messages": [{"role": "user", "content": sys.argv[2]}],
    "stream": False,
    "think": False,
    "options": {"num_predict": 64}
}))
' "${MODEL_NAME}" "${PROMPT}")"

echo "Testing model '${MODEL_NAME}' at http://${OLLAMA_HOST}/api/chat ..."
curl -fsS -X POST "http://${OLLAMA_HOST}/api/chat" \
  -H "Content-Type: application/json" \
  -d "${PAYLOAD}" | python3 -c '
import json, sys
data = json.load(sys.stdin)
msg = data.get("message", {}).get("content", "").strip()
dur = data.get("total_duration", 0) / 1e9
eval_count = data.get("eval_count", 0)
eval_dur = data.get("eval_duration", 0) / 1e9
tps = (eval_count / eval_dur) if eval_dur > 0 else 0.0
print(f"Response ({dur:.2f}s | {eval_count} tok | {tps:.2f} tok/s): {msg}")
'
