import calendar
import json
import logging
import time
from datetime import date

from app.core.arabic import (
    apply_default_year,
    extract_date_range,
    normalize_arabic_numbers,
    normalize_name,
)
from app.core.base import ClarificationNeeded, DomainDefinition, ToolDefinition
from app.core.registry import discover_domains, get_tool
from app.domains.sales.matching import get_latest_sales_year
from app.llm import call_tool_llm


logger = logging.getLogger(__name__)

GREETING_WORDS = frozenset(
    {
        "مرحبا",
        "اهلا",
        "هلا",
        "السلام عليكم",
        "سلام",
        "صباح الخير",
        "مساء الخير",
        "هاي",
        "hello",
        "hi",
        "hey",
    }
)

GREETING_REPLY = (
    "أهلاً بك! أنا مساعد المبيعات لمنظومة Perfumes_v2.\n"
    "يمكنك سؤالي عن:\n"
    "- إجمالي المبيعات (مثلاً: كم إجمالي المبيعات في شهر 2 سنة 2025؟)\n"
    "- تفصيل المبيعات حسب وسيلة الدفع أو الديون\n"
    "- مبيعات منتج محدد (مثلاً: مبيعات المنتج عود ملكي لشهر 5)"
)

YES_WORDS = frozenset({"نعم", "اي", "ايوة", "ايوه", "ايه", "صح", "تمام", "موافق", "yes", "ok"})
NO_WORDS = frozenset({"لا", "غلط", "الغاء", "إلغاء", "no", "cancel"})

TOOL_ALIASES: dict[str, str] = {
    "get_product_sales": "get_product_sales_report",
    "product_sales": "get_product_sales_report",
    "sales_report": "get_sales_report",
    "get_sales": "get_sales_report",
    "sales_by_payment": "get_sales_by_payment_method",
    "payment_breakdown": "get_sales_by_payment_method",
    "sellers_payment_breakdown": "get_sellers_payment_breakdown",
    "get_sellers_sales": "get_sellers_payment_breakdown",
}

MULTI_SELLER_PHRASES = (
    "للبائعين",
    "البائعين",
    "كل البائعين",
    "جميع البائعين",
    "لكل بائع",
    "تفصيلات البائعين",
    "للكاشيرات",
    "الكاشيرات",
    "لكل كاشير",
    "بين البائعين",
    "مبيعات البائعين",
)

# Lightweight in-memory pending confirmations per browser session.
_PENDING_CONFIRMATIONS: dict[str, dict] = {}

TEXTUAL_FILTERS = frozenset(
    {
        "salesperson_name",
        "customer_name",
        "payment_method_name",
        "category_name",
        "product_names",
        "product_name",
    }
)


def select_domain(user_message: str, default_domain: str = "sales") -> DomainDefinition:
    """Stage 1: pick the best matching business domain from discovered manifests."""
    norm_message = normalize_name(user_message)
    domains = sorted(discover_domains().values(), key=lambda d: d.priority, reverse=True)
    for domain in domains:
        if domain.keywords and any(normalize_name(k) in norm_message for k in domain.keywords):
            return domain
    all_domains = discover_domains()
    if default_domain in all_domains:
        return all_domains[default_domain]
    return domains[0]


def select_tool(user_message: str, default_tool: str = "get_sales_report") -> ToolDefinition:
    """Stage 2: pick the best matching tool within the selected domain."""
    domain = select_domain(user_message)
    norm_message = normalize_name(user_message)
    candidates = sorted(domain.tools, key=lambda t: t.priority, reverse=True)
    for tool in candidates:
        if tool.keywords and any(normalize_name(k) in norm_message for k in tool.keywords):
            return tool
    if domain.default_tool:
        return get_tool(domain.default_tool)
    return get_tool(default_tool)


def _expand_compact_args(arguments: dict, tool: ToolDefinition, user_message: str) -> dict:
    """Map compact LLM keys (m1, m2, y, seller, customer, ...) to canonical DB filter names."""
    expanded: dict = {}
    key_map = {
        "seller": "salesperson_name",
        "customer": "customer_name",
        "payment": "payment_method_name",
        "category": "category_name",
        "product": "product_name" if "product_name" in tool.allowed_params else "product_names",
    }

    m1 = arguments.get("m1")
    m2 = arguments.get("m2")
    y = arguments.get("y")

    for key, value in arguments.items():
        if key in {"m1", "m2", "y"}:
            continue
        expanded[key_map.get(key, key)] = value

    if m1 is not None or m2 is not None:
        start_m = int(m1 if m1 is not None else m2)
        end_m = int(m2 if m2 is not None else start_m)
        if 1 <= start_m <= 12 and 1 <= end_m <= 12 and start_m <= end_m:
            year = int(y) if (y is not None and 2000 <= int(y) <= 2100) else get_latest_sales_year()
            if year is not None:
                last_day = calendar.monthrange(year, end_m)[1]
                expanded["date_from"] = date(year, start_m, 1).isoformat()
                expanded["date_to"] = date(year, end_m, last_day).isoformat()
    elif y is not None and 2000 <= int(y) <= 2100:
        year = int(y)
        expanded.setdefault("date_from", date(year, 1, 1).isoformat())
        expanded.setdefault("date_to", date(year, 12, 31).isoformat())

    return expanded


def validate_arguments(arguments, tool: ToolDefinition) -> dict:
    if not isinstance(arguments, dict):
        raise ValueError("Invalid tool arguments.")

    cleaned = {}
    for key, value in arguments.items():
        if key not in tool.allowed_params:
            logger.warning("Dropping unsupported parameter '%s' for tool '%s'", key, tool.name)
            continue
        if value is None or value == "":
            continue
        if key in {"m1", "m2", "y"}:
            try:
                num = int(value)
            except (TypeError, ValueError):
                logger.warning("Dropping invalid integer arg: %s=%r", key, value)
                continue
            cleaned[key] = num
        elif key in {"date_from", "date_to"}:
            if not isinstance(value, str) or len(value) != 10:
                logger.warning("Dropping malformed date from LLM: %s=%r", key, value)
                continue
            try:
                date.fromisoformat(value)
            except ValueError:
                logger.warning("Dropping invalid date from LLM: %s=%r", key, value)
                continue
            cleaned[key] = value
        else:
            if not isinstance(value, str) or not value.strip():
                raise ValueError(f"Invalid value for {key}.")
            cleaned[key] = value.strip(" '\"`,،.!?")
    return _expand_compact_args(cleaned, tool, "")


def remove_unrequested_filters(arguments: dict, user_message: str) -> dict:
    """Keep only textual filters explicitly mentioned by the user (Arabic-normalized)."""
    cleaned = {}
    normalized_message = normalize_name(normalize_arabic_numbers(user_message))

    for key, value in arguments.items():
        if key not in TEXTUAL_FILTERS:
            cleaned[key] = value
            continue
        if not isinstance(value, str):
            continue
        value = value.strip()
        if not value:
            continue
        normalized_value = normalize_name(normalize_arabic_numbers(value))
        if normalized_value and normalized_value in normalized_message:
            cleaned[key] = value
        else:
            logger.info("Ignored unrequested filter: %s = %s", key, value)
    return cleaned


def prepare_arguments(raw_args: dict, tool: ToolDefinition, user_message: str) -> dict:
    arguments = validate_arguments(raw_args, tool)
    arguments = remove_unrequested_filters(arguments, user_message)

    # Guard against 4B date hallucinations when user gives explicit month/range.
    extracted_dates = extract_date_range(user_message, latest_year_fn=get_latest_sales_year)
    if extracted_dates:
        if (
            arguments.get("date_from") != extracted_dates["date_from"]
            or arguments.get("date_to") != extracted_dates["date_to"]
        ):
            logger.info(
                "Date guard corrected LLM dates %s -> %s",
                {k: arguments.get(k) for k in ("date_from", "date_to")},
                extracted_dates,
            )
        arguments.update(extracted_dates)
    else:
        arguments = apply_default_year(arguments, user_message, get_latest_sales_year)

    return arguments


def is_greeting(user_message: str) -> bool:
    cleaned = normalize_name(user_message).strip("!.؟?,، ")
    return cleaned in {normalize_name(g) for g in GREETING_WORDS}


def _is_affirmative(message: str) -> bool:
    return normalize_name(message).strip("!.؟?,، ") in {normalize_name(w) for w in YES_WORDS}


def _is_negative(message: str) -> bool:
    return normalize_name(message).strip("!.؟?,، ") in {normalize_name(w) for w in NO_WORDS}


def _execute_tool(tool: ToolDefinition, arguments: dict, user_message: str) -> tuple[str, dict]:
    logger.info("Executing %s | args=%s", tool.name, json.dumps(arguments, ensure_ascii=False))
    db_start = time.perf_counter()
    result = tool.handler(arguments, user_message)
    logger.info("DB query done in %.3fs", time.perf_counter() - db_start)
    return (
        tool.formatter(result, arguments),
        {
            "tool": tool.name,
            "domain": tool.domain,
            "filters": arguments,
            "result": result,
        },
    )


def chat_with_data(user_message: str, session_id: str = "default") -> tuple[str, dict | None]:
    total_start = time.perf_counter()

    # Handle pending product confirmation ("نعم" / "لا") instantly with zero LLM call.
    pending = _PENDING_CONFIRMATIONS.get(session_id)
    if pending:
        if _is_affirmative(user_message):
            _PENDING_CONFIRMATIONS.pop(session_id, None)
            tool = pending["tool"]
            args = dict(pending["arguments"])
            suggested = pending["suggested_name"]
            if "product_name" in tool.allowed_params:
                args["product_name"] = suggested
            else:
                args["product_names"] = suggested
            answer, report = _execute_tool(tool, args, pending["original_message"])
            logger.info("Confirmed pending product '%s' in %.2fs", suggested, time.perf_counter() - total_start)
            return answer, report
        if _is_negative(user_message):
            _PENDING_CONFIRMATIONS.pop(session_id, None)
            return "تم الإلغاء. يرجى كتابة اسم المنتج الصحيح.", None
        # Any other message starts a fresh turn.
        _PENDING_CONFIRMATIONS.pop(session_id, None)

    if is_greeting(user_message):
        logger.info("Handled greeting directly (no LLM call)")
        return GREETING_REPLY, None

    domain = select_domain(user_message)
    allowed_tools = {t.name: t for t in domain.tools}
    logger.info("Routed domain=%s | candidate_tools=%s", domain.name, list(allowed_tools))

    tool_calls, metrics = call_tool_llm(user_message, list(domain.tools))
    if not tool_calls:
        fallback_text = metrics.get("content") or (
            "لم أفهم طلب التقرير المطلوب. يمكنك السؤال عن إجمالي المبيعات، "
            "تفصيل وسائل الدفع، أو مبيعات منتج محدد."
        )
        logger.info("No tool call returned; replying conversationally")
        return fallback_text, None

    answers = []
    reports = []
    for tool_call in tool_calls:
        fn = tool_call.get("function", {})
        raw_tool_name = fn.get("name", "")
        tool_name = TOOL_ALIASES.get(raw_tool_name, raw_tool_name)
        raw_args = fn.get("arguments", {}) or {}

        norm_msg = normalize_name(user_message)

        # Guard BEFORE strict tool_name check: plural sellers breakdown
        # ("للبائعين" / "لكل بائع" / "الكاشيرات") always routes to get_sellers_payment_breakdown
        # even when the fine-tuned 1.7B model invents an unseen name like get_sales_by_seller.
        if (
            "get_sellers_payment_breakdown" in allowed_tools
            and any(normalize_name(p) in norm_msg for p in MULTI_SELLER_PHRASES)
        ):
            logger.info("Routed plural-seller query (%s) -> get_sellers_payment_breakdown", tool_name)
            tool_name = "get_sellers_payment_breakdown"

        # If model picked by_payment_method while filtering a single payment method, switch to get_sales_report.
        if (
            tool_name == "get_sales_by_payment_method"
            and ("payment" in raw_args or "payment_method_name" in raw_args)
            and "get_sales_report" in allowed_tools
        ):
            logger.info("Switched get_sales_by_payment_method -> get_sales_report (single payment filter)")
            tool_name = "get_sales_report"

        if tool_name not in allowed_tools:
            raise ValueError(f"Unexpected tool selected by model: {tool_name}")

        tool = allowed_tools[tool_name]
        arguments = prepare_arguments(raw_args, tool, user_message)

        # Guard: if the user asked about a specific product without extra summary-only filters,
        # route to get_product_sales_report so they see the actual product line total (not full invoice total).
        if (
            tool.name == "get_sales_report"
            and arguments.get("product_names")
            and not any(
                arguments.get(k)
                for k in ("salesperson_name", "customer_name", "payment_method_name", "category_name")
            )
            and "get_product_sales_report" in allowed_tools
        ):
            logger.info("Routed product-only get_sales_report -> get_product_sales_report")
            tool = allowed_tools["get_product_sales_report"]
            arguments["product_name"] = arguments.pop("product_names")
            arguments = {k: v for k, v in arguments.items() if k in tool.allowed_params}

        # Guard: if the user asked for payment methods breakdown ("وسائل الدفع"/"طرق الدفع")
        # without naming a single method, use get_sales_by_payment_method.
        norm_msg = normalize_name(user_message)
        if (
            tool.name == "get_sales_report"
            and not arguments.get("payment_method_name")
            and any(w in norm_msg for w in ("وسائل الدفع", "طرق الدفع", "تفصيل وسائل", "توضيح وسائل"))
            and "get_sales_by_payment_method" in allowed_tools
        ):
            logger.info("Routed payment breakdown phrase -> get_sales_by_payment_method")
            tool = allowed_tools["get_sales_by_payment_method"]
            arguments = {k: v for k, v in arguments.items() if k in tool.allowed_params}

        # Guard: if the user explicitly asked about a seller/cashier ("البائع"/"الكاشير")
        # and not a product, move misclassified product/product_names into salesperson_name.
        norm_msg = normalize_name(user_message)
        has_seller_word = any(w in norm_msg for w in ("البائع", "بائع", "الكاشير", "كاشير"))
        has_product_word = any(w in norm_msg for w in ("المنتج", "منتج", "المنتجات", "منتجات"))
        if has_seller_word and not has_product_word:
            if tool.name == "get_product_sales_report" and "get_sales_report" in allowed_tools:
                logger.info("Corrected misrouted seller query from get_product_sales_report -> get_sales_report")
                tool = allowed_tools["get_sales_report"]
                if arguments.get("product_name") and not arguments.get("salesperson_name"):
                    arguments["salesperson_name"] = arguments.pop("product_name")
            elif tool.name == "get_sales_report" and arguments.get("product_names") and not arguments.get("salesperson_name"):
                logger.info("Moved misclassified product_names -> salesperson_name: %s", arguments["product_names"])
                arguments["salesperson_name"] = arguments.pop("product_names")

        try:
            answer, report = _execute_tool(tool, arguments, user_message)
        except ClarificationNeeded as prompt:
            if prompt.suggested_name:
                _PENDING_CONFIRMATIONS[session_id] = {
                    "tool": tool,
                    "arguments": arguments,
                    "suggested_name": prompt.suggested_name,
                    "original_message": user_message,
                }
            raise

        answers.append(answer)
        reports.append(report)

    logger.info("Total request time: %.2fs", time.perf_counter() - total_start)
    payload = reports[0] if len(reports) == 1 else {"reports": reports}
    return "\n\n".join(answers), payload


def chat(user_message: str) -> str:
    answer, _ = chat_with_data(user_message)
    return answer
