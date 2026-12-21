import json
import logging
import time

import httpx

from app.config import BASE_DIR, get_active_model, get_ollama_chat_url
from app.core.base import ToolDefinition


logger = logging.getLogger(__name__)
PROMPT_FILE = BASE_DIR / "prompts" / "system.txt"


def load_system_prompt() -> str:
    return PROMPT_FILE.read_text(encoding="utf-8")


def _parse_json_tool_call(content: str) -> list[dict]:
    """Parse direct JSON tool call emitted by fine-tuned models (e.g. qwen3-1.7b-sales)."""
    text = (content or "").strip()
    if not text.startswith("{"):
        start = text.find("{")
        end = text.rfind("}")
        if start == -1 or end <= start:
            return []
        text = text[start : end + 1]
    try:
        parsed = json.loads(text)
    except json.JSONDecodeError:
        return []
    if isinstance(parsed, dict) and isinstance(parsed.get("name"), str):
        args = parsed.get("arguments", {})
        if isinstance(args, dict):
            return [{"function": {"name": parsed["name"], "arguments": args}}]
    return []


def _uses_direct_json_mode(model: str) -> bool:
    return "sales" in model.lower()


def call_tool_llm(
    user_message: str,
    tools: list[ToolDefinition],
    model: str | None = None,
    timeout: float = 120.0,
) -> tuple[list[dict], dict]:
    """Call project-local Ollama to extract structured tool calls."""
    target_model = model or get_active_model()
    ollama_url = get_ollama_chat_url()
    direct_json = _uses_direct_json_mode(target_model)

    payload = {
        "model": target_model,
        "messages": [
            {"role": "system", "content": load_system_prompt()},
            {"role": "user", "content": user_message},
        ],
        "stream": False,
        "think": False,
        "keep_alive": -1,
        "options": {
            "num_ctx": 768,
            "num_predict": 64,
            "temperature": 0,
        },
    }
    if not direct_json:
        payload["tools"] = [tool.schema for tool in tools]
        payload["tool_choice"] = "required"

    start = time.perf_counter()
    with httpx.Client(timeout=timeout) as client:
        response = client.post(ollama_url, json=payload)
        response.raise_for_status()
        result = response.json()
    elapsed = time.perf_counter() - start

    eval_count = result.get("eval_count", 0)
    eval_dur = result.get("eval_duration", 0) / 1e9
    tps = (eval_count / eval_dur) if eval_dur > 0 else 0.0
    logger.info(
        "LLM call | model=%s | %.2fs | %d tok | %.2f tok/s | mode=%s",
        target_model,
        elapsed,
        eval_count,
        tps,
        "direct-json" if direct_json else "tools",
    )

    message = result.get("message", {})
    tool_calls = message.get("tool_calls", [])
    content = (message.get("content") or "").strip()
    if not tool_calls and content:
        tool_calls = _parse_json_tool_call(content)

    metrics = {"elapsed": elapsed, "eval_count": eval_count, "tps": tps, "content": content}
    return tool_calls, metrics
