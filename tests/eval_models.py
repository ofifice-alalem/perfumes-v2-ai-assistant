"""Benchmark tool-calling accuracy and latency using the domain router."""

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from app.config import get_active_model, get_ollama_chat_url  # noqa: E402
from app.core.arabic import normalize_name  # noqa: E402
from app.llm import call_tool_llm  # noqa: E402
from app.router import prepare_arguments, select_domain  # noqa: E402


CASES_FILE = Path(__file__).resolve().parent / "eval_cases.json"


def args_match(expected: dict, actual: dict) -> tuple[bool, list[str]]:
    mismatches = []
    for key, exp_val in expected.items():
        act_val = actual.get(key)
        if act_val is None:
            mismatches.append(f"missing {key} (expected '{exp_val}')")
        elif normalize_name(str(exp_val)) != normalize_name(str(act_val)):
            mismatches.append(f"{key}: expected '{exp_val}', got '{act_val}'")
    return len(mismatches) == 0, mismatches


def main() -> None:
    model = sys.argv[1] if len(sys.argv) > 1 else get_active_model()
    cases = json.loads(CASES_FILE.read_text(encoding="utf-8"))

    print(f"Benchmarking '{model}' at {get_ollama_chat_url()} ({len(cases)} cases)\n")
    passed = 0
    total_time = 0.0

    for case in cases:
        domain = select_domain(case["prompt"])
        allowed_tools = {t.name: t for t in domain.tools}
        tool_calls, metrics = call_tool_llm(case["prompt"], list(domain.tools), model=model)
        elapsed = metrics["elapsed"]
        tps = metrics["tps"]
        total_time += elapsed

        if not tool_calls:
            print(f"[FAIL] {case['id']} ({elapsed:.2f}s | {tps:.1f} tok/s): no tool_call")
            continue

        fn = tool_calls[0].get("function", {})
        tool_name = fn.get("name", "")
        tool_ok = tool_name == case["expected_tool"]
        if tool_name in allowed_tools:
            final_args = prepare_arguments(fn.get("arguments", {}), allowed_tools[tool_name], case["prompt"])
            ok_args, mismatches = args_match(case["expected_args"], final_args)
        else:
            ok_args, mismatches = False, [f"unknown tool '{tool_name}'"]

        if tool_ok and ok_args:
            passed += 1
            print(f"[PASS] {case['id']} ({elapsed:.2f}s | {tps:.1f} tok/s)")
        else:
            reasons = []
            if not tool_ok:
                reasons.append(f"tool {fn.get('name')} != {case['expected_tool']}")
            reasons.extend(mismatches)
            print(f"[FAIL] {case['id']} ({elapsed:.2f}s | {tps:.1f} tok/s): {'; '.join(reasons)}")

    print(f"\nSummary: {passed}/{len(cases)} passed | total {total_time:.2f}s | avg {total_time/len(cases):.2f}s/case")


if __name__ == "__main__":
    main()
